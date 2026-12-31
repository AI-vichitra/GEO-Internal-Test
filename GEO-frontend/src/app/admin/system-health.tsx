"use client";
import {useEffect,useState} from 'react';
type Project={id:string;name:string;is_active:boolean;sync_status:string|null;sync_started_at:string|null;last_sync_at:string|null};
type Failure={session_id:string;brand_name:string;project_id:string|null;timestamp:string;error_message:string|null};
type Health={checked_at:string;api:{status:string;detail:string};database:{status:string;detail?:string};scheduler:{in_process_enabled:boolean;runtime_status:string;last_run:string|null};projects:Project[]|null;failures:Failure[]|null;unavailable_services:string[]};
const date=(v:string|null)=>v?new Date(v).toLocaleString():'Not available';
const Status=({value}:{value:string})=><span className={`admin-status ${value.toLowerCase()==='responding'?'active':value.toLowerCase()==='error'?'expired':''}`}><span/>{value}</span>;
export default function SystemHealth(){const [data,setData]=useState<Health|null>(null),[error,setError]=useState(''),[loading,setLoading]=useState(true),[retry,setRetry]=useState(0);
 useEffect(()=>{let active=true;setLoading(true);setError('');fetch('/api/admin/system-health',{headers:{Authorization:`Bearer ${sessionStorage.getItem('geo_admin_token')}`}}).then(async r=>{if(!r.ok)throw Error(r.status===401?'Admin session expired. Please sign in again.':'Unable to load system health.');return r.json()}).then(d=>{if(active)setData(d)}).catch(e=>{if(active){setData(null);setError(e.message)}}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[retry]);
 return <div className="admin-panel"><div className="admin-panel-heading"><div>{data&&!loading&&<p className="admin-muted">Last checked: {date(data.checked_at)}</p>}</div><button className="admin-button-secondary" onClick={()=>setRetry(retry+1)}>Refresh</button></div>{loading?<p className="admin-loading">Checking available data…</p>:error?<div role="alert" className="admin-error">{error}</div>:data&&<><div className="admin-table"><table><thead><tr><th>Component</th><th>Status</th><th>Details</th></tr></thead><tbody><tr><td>Application connection</td><td><Status value={data.api.status==='responding'?'Responding':data.api.status}/></td><td>{data.api.status==='responding'?'The application answered the check.':data.api.detail}</td></tr><tr><td>Project data</td><td><Status value={data.database.status==='responding'?'Responding':data.database.status==='error'?'Error':'Status unknown'}/></td><td>{data.database.status==='responding'?'Project records were read successfully.':data.database.detail||'No status information is available.'}</td></tr><tr><td>Scheduled checks</td><td><Status value={data.scheduler.runtime_status==='Not available'?'Status unknown':data.scheduler.runtime_status}/></td><td>{data.scheduler.in_process_enabled?'In-process scheduler enabled.':'In-process scheduler disabled; external schedule unknown.'} {data.scheduler.last_run?`Last run: ${date(data.scheduler.last_run)}.`:'Last run unknown.'}</td></tr>{data.unavailable_services.map(s=><tr key={s}><td>{s==='Selenium'?'Browser automation':s==='External AI providers'?'AI services':s}</td><td><Status value="Status unknown"/></td><td>No status information is available.</td></tr>)}</tbody></table></div>
      <section className="mt-6" aria-labelledby="project-syncs-heading">
        <div className="admin-panel-heading admin-health-heading">
          <h2 id="project-syncs-heading">Project syncs</h2>
        </div>
        {data.projects === null ? (
          <p>Not available</p>
        ) : data.projects.length === 0 ? (
          <p>No projects available.</p>
        ) : (
          <div className="admin-table">
            <table>
              <thead><tr><th>Project</th><th>Monitoring</th><th>Sync status</th><th>Sync started</th><th>Last sync</th></tr></thead>
              <tbody>
                {data.projects.map(project => (
                  <tr key={project.id}>
                    <td>{project.name}</td>
                    <td>{project.is_active ? 'Enabled' : 'Disabled'}</td>
                    <td>{project.sync_status || 'Not available'}</td>
                    <td>{date(project.sync_started_at)}</td>
                    <td>{date(project.last_sync_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="mt-6" aria-labelledby="analysis-failures-heading">
        <div className="admin-panel-heading admin-health-heading">
          <h2 id="analysis-failures-heading">Recent analysis failures</h2>
        </div>
        {data.failures === null ? (
          <p>Not available</p>
        ) : data.failures.length === 0 ? (
          <p className="rounded-lg bg-slate-50 px-4 py-3 text-sm text-slate-600">No recorded failures.</p>
        ) : (
          <>
            <p className="admin-muted mb-3 text-sm">Latest 20 failed sessions, including manual runs.</p>
            <div className="admin-table">
              <table>
                <thead><tr><th>Time</th><th>Brand / session</th><th>Project</th><th>Error details</th></tr></thead>
                <tbody>
                  {data.failures.map(failure => (
                    <tr key={failure.session_id}>
                      <td>{date(failure.timestamp)}</td>
                      <td>{failure.brand_name}<small>{failure.session_id}</small></td>
                      <td>{failure.project_id || 'Not available'}</td>
                      <td>{failure.error_message || 'Not available'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </>}</div>
}
