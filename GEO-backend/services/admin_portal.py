"""Separate, opt-in super-admin API. Credentials are supplied by the environment."""
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, conint
from services.database_manager import supabase
from services.plan_limits import PLAN_LIMITS, custom_project_quota

router = APIRouter(prefix='/api/admin', tags=['admin'])

class Login(BaseModel):
    username: str
    password: str

ProjectLimit = conint(strict=True, ge=1, le=2147483647)


class Change(BaseModel):
    plan: str
    expiry: Optional[datetime] = None
    expected_plan: Optional[str] = None
    expected_expiry: Optional[datetime] = None
    custom_project_limit: Optional[ProjectLimit] = None
    expected_custom_project_limit: Optional[ProjectLimit] = None

class DeleteUser(BaseModel):
    confirmation_email: str

def config():
    values = [os.getenv('ADMIN_USERNAME'), os.getenv('ADMIN_PASSWORD_HASH'), os.getenv('ADMIN_JWT_SECRET')]
    if not all(values) or len(values[2]) < 32:
        raise HTTPException(503, 'Admin authentication is not configured')
    return values

def authorize(authorization: Optional[str] = Header(None)):
    username, _, secret = config()
    try:
        if not authorization or not authorization.startswith('Bearer '):
            raise ValueError()
        payload = jwt.decode(authorization[7:], secret, algorithms=['HS256'], options={'require': ['exp', 'sub', 'scope']})
        if payload['scope'] != 'super_admin' or not hmac.compare_digest(payload['sub'], username):
            raise ValueError()
        return username
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, 'Admin authentication required')

@router.post('/login')
def login(body: Login):
    username, password_hash, secret = config()
    try:
        valid = bcrypt.checkpw(body.password.encode(), password_hash.encode())
    except (ValueError, TypeError):
        valid = False
    if not (hmac.compare_digest(body.username, username) and valid):
        raise HTTPException(401, 'Invalid credentials')
    now = datetime.now(timezone.utc)
    return {'token': jwt.encode({'sub': username, 'scope': 'super_admin', 'iat': now, 'exp': now + timedelta(hours=2)}, secret, algorithm='HS256')}

def all_rows(table, columns):
    rows, offset = [], 0
    while True:
        page = supabase.table(table).select(columns).range(offset, offset + 499).execute().data or []
        rows.extend(page)
        if len(page) < 500:
            return rows
        offset += len(page)

def effective(user):
    end = user.get('subscription_end')
    expiry = None
    try:
        expiry = datetime.fromisoformat(end.replace('Z', '+00:00')) if end else None
        if expiry and expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        active = user.get('subscription_status') == 'active' and expiry is not None and expiry > datetime.now(timezone.utc)
    except (ValueError, TypeError):
        active = False
    return 'active' if active else ('expired' if expiry and expiry <= datetime.now(timezone.utc) and user.get('subscription_plan') not in (None, 'free') else 'inactive')

@router.get('/data')
def data(actor: str = Depends(authorize)):
    try:
        users = all_rows('users', 'id,email,created_at,subscription_plan,subscription_status,subscription_end,custom_project_limit')
        projects = all_rows('projects', 'id,user_id,is_active')
        audit = supabase.table('admin_audit_log').select('actor,affected_user,action,previous_values,new_values,created_at').order('created_at', desc=True).limit(20).execute().data or []
        for user in users:
            owned = [p for p in projects if p['user_id'] == user['id']]
            user['project_count'] = len(owned)
            user['scheduled_count'] = sum(bool(p.get('is_active')) for p in owned)
            user['effective_status'] = effective(user)
            effective_plan = (user.get('subscription_plan') or 'free').lower() if user['effective_status'] == 'active' else 'free'
            custom_limit = custom_project_quota(user.get('subscription_plan'), user['effective_status'] == 'active',
                                               user.get('custom_project_limit'))
            user['project_limit'] = custom_limit if custom_limit is not None else PLAN_LIMITS.get(effective_plan, PLAN_LIMITS['free'])['max_projects']
        return {'users': users, 'project_count': len(projects), 'active_subscriptions': sum(u['effective_status'] == 'active' for u in users), 'audit': audit}
    except Exception:
        raise HTTPException(503, 'Unable to load admin data')

@router.get('/payments')
def payments(actor: str = Depends(authorize)):
    try:
        rows = all_rows('payment_transactions', 'id,user_id,user_email,razorpay_order_id,razorpay_payment_id,plan_name,billing_cycle,status,created_at,amount,currency')
        users = all_rows('users', 'id,subscription_plan,subscription_end')
        audit = all_rows('admin_audit_log', 'id,affected_user,action,new_values,created_at')
        latest = {}
        for entry in sorted(audit, key=lambda e: (e.get('created_at') or '', e['id']), reverse=True):
            if entry.get('action') == 'subscription_changed':
                latest.setdefault(entry['affected_user'], entry)
        def same_time(a, b):
            if not a or not b:
                return not a and not b
            try:
                return datetime.fromisoformat(a.replace('Z', '+00:00')) == datetime.fromisoformat(b.replace('Z', '+00:00'))
            except (ValueError, TypeError, AttributeError):
                return False
        assigned = {u['id']: latest[u['id']].get('created_at') for u in users if u['id'] in latest
                    and (latest[u['id']].get('new_values') or {}).get('plan') == u.get('subscription_plan')
                    and same_time((latest[u['id']].get('new_values') or {}).get('expiry'), u.get('subscription_end'))}
        return {'payments': [row for row in rows if row.get('status') == 'verified'],
                'admin_assigned_user_ids': list(assigned), 'admin_assignment_dates': assigned}
    except Exception:
        raise HTTPException(503, 'Unable to load payments')

@router.get('/audit')
def audit_log(actor: str = Depends(authorize)):
    try:
        users = {u['id']: u['email'] for u in all_rows('users', 'id,email')}
        entries, offset = [], 0
        while True:
            batch = (supabase.table('admin_audit_log')
                     .select('id,actor,affected_user,action,previous_values,new_values,created_at')
                     .order('created_at', desc=True).order('id', desc=True)
                     .range(offset, offset + 499).execute().data or [])
            entries.extend(batch)
            if len(batch) < 500:
                break
            offset += len(batch)
        for entry in entries:
            entry['affected_email'] = users.get(entry['affected_user']) or (entry.get('previous_values') or {}).get('email')
            entry['role'] = 'Super Admin'
        return {'entries': entries}
    except Exception:
        raise HTTPException(503, 'Unable to load audit log')

@router.get('/system-health')
def system_health(actor: str = Depends(authorize)):
    checked_at = datetime.now(timezone.utc).isoformat()
    result = {
        'checked_at': checked_at,
        'api': {'status': 'responding', 'detail': 'This API process responded; external services were not checked.'},
        'scheduler': {'in_process_enabled': os.getenv('ENABLE_SCHEDULER', 'false').lower() == 'true',
                      'runtime_status': 'Not available', 'last_run': None},
        'database': {'status': 'Not available'},
        'projects': None, 'failures': None,
        'unavailable_services': ['Selenium', 'External AI providers'],
    }
    try:
        result['projects'] = all_rows('projects', 'id,name,is_active,sync_status,sync_started_at,last_sync_at')
        result['database'] = {'status': 'responding', 'detail': 'Project records read successfully.'}
    except Exception:
        result['database'] = {'status': 'error', 'detail': 'Unable to read project records.'}
    try:
        result['failures'] = (supabase.table('analysis_sessions')
            .select('session_id,project_id,brand_name,status,timestamp,error_message')
            .eq('status', 'error').order('timestamp', desc=True).limit(20).execute().data or [])
    except Exception:
        pass
    return result

@router.get('/projects')
def projects(actor: str = Depends(authorize)):
    try:
        users = all_rows('users', 'id,email')
        owners = {u['id']: u['email'] for u in users}
        rows = all_rows('projects', 'id,user_id,name,website_url,is_active,sync_status,last_sync_at')
        prompts = all_rows('monitored_prompts', 'project_id,prompt_text,is_active')
        sessions = all_rows('analysis_sessions', 'session_id,project_id,status,timestamp,error_message')
        for row in rows:
            row['owner'] = owners.get(row['user_id'])
            row['prompts'] = [p for p in prompts if p['project_id'] == row['id']]
            row['sessions'] = [s for s in sessions if s.get('project_id') == row['id']]
        return {'projects': rows}
    except Exception:
        raise HTTPException(503, 'Unable to load projects')

@router.post('/subscriptions/{user_id}')
def change(user_id: str, body: Change, actor: str = Depends(authorize)):
    if body.plan not in ('free', 'lite', 'growth', 'custom', 'pro', 'enterprise'):
        raise HTTPException(422, 'Invalid plan')
    if (body.plan == 'free') != (body.expiry is None):
        raise HTTPException(422, 'Free plans must have no expiry; paid plans require one')
    if body.expiry and body.expiry.tzinfo is None:
        raise HTTPException(422, 'Expiry must include a timezone')
    if body.plan != 'custom' and body.custom_project_limit is not None:
        raise HTTPException(422, 'Project limit can only be set for Custom')
    try:
        supabase.rpc('admin_set_subscription', {
            'p_user_id': user_id,
            'p_actor': actor,
            'p_plan': body.plan + ' plan' if body.plan in ('lite', 'growth', 'custom', 'pro') else body.plan,
            'p_end': body.expiry.isoformat() if body.expiry else None,
            'p_expected_plan': body.expected_plan,
            'p_expected_end': body.expected_expiry.isoformat() if body.expected_expiry else None,
            'p_custom_limit': body.custom_project_limit,
            'p_expected_custom_limit': body.expected_custom_project_limit,
        }).execute()
        return {'ok': True}
    except Exception as exc:
        if 'Subscription changed' in str(exc):
            raise HTTPException(409, 'Subscription changed; refresh and retry')
        if 'User not found' in str(exc):
            raise HTTPException(404, 'User not found')
        raise HTTPException(503, 'Unable to update subscription')

@router.post('/users/{user_id}/delete')
def delete_user(user_id: str, body: DeleteUser, actor: str = Depends(authorize)):
    """Delete only when the database allows it; never delete related records piecemeal."""
    try:
        supabase.rpc('admin_delete_user', {'p_user_id': user_id, 'p_email': body.confirmation_email, 'p_actor': actor}).execute()
        return {'ok': True}
    except HTTPException:
        raise
    except Exception as exc:
        if 'User not found' in str(exc):
            raise HTTPException(404, 'User not found')
        if 'Email confirmation does not match' in str(exc):
            raise HTTPException(400, 'Email confirmation does not match')
        if '23503' in str(exc):
            raise HTTPException(409, 'This user has related records and cannot be deleted until their retention is resolved')
        raise HTTPException(503, 'Unable to delete user')
