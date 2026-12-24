-- Fresh development databases only. Run as a privileged database administrator.
BEGIN;

CREATE TABLE public.users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now(),
  subscription_plan TEXT,
  subscription_status TEXT DEFAULT 'inactive',
  subscription_start TIMESTAMPTZ,
  subscription_end TIMESTAMPTZ,
  billing_cycle TEXT,
  razorpay_payment_id TEXT
);

CREATE TABLE public.projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  name TEXT NOT NULL, website_url TEXT, industry TEXT,
  update_frequency TEXT DEFAULT '24h', is_active BOOLEAN DEFAULT FALSE,
  sync_status TEXT NOT NULL DEFAULT 'idle', sync_started_at TIMESTAMPTZ,
  last_sync_at TIMESTAMPTZ, created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE public.analysis_sessions (
  session_id TEXT PRIMARY KEY, user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  project_id UUID REFERENCES public.projects(id) ON DELETE SET NULL,
  brand_name TEXT NOT NULL, product_name TEXT, industry TEXT, website_url TEXT,
  timestamp TEXT NOT NULL, research_data JSONB, keywords JSONB, brand_aliases JSONB,
  status TEXT DEFAULT 'pending', current_step TEXT, progress INTEGER DEFAULT 0, error_message TEXT
);
CREATE TABLE public.cohorts (
  id SERIAL PRIMARY KEY, session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  cohort_name TEXT NOT NULL, cohort_description TEXT, prompt_count INTEGER,
  cohort_order INTEGER, timestamp TEXT NOT NULL
);
CREATE TABLE public.prompts_cohort_mapping (
  id SERIAL PRIMARY KEY, session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  cohort_id INTEGER NOT NULL REFERENCES public.cohorts(id), prompt_text TEXT NOT NULL,
  prompt_index INTEGER, selected BOOLEAN DEFAULT FALSE, timestamp TEXT NOT NULL
);
CREATE TABLE public.llm_responses (
  id SERIAL PRIMARY KEY, prompt_id TEXT NOT NULL,
  session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  project_id UUID REFERENCES public.projects(id) ON DELETE SET NULL,
  llm_name TEXT NOT NULL, prompt_text TEXT NOT NULL, response_text TEXT NOT NULL,
  citations JSONB, timestamp TEXT NOT NULL
);
CREATE TABLE public.scoring_results (
  id SERIAL PRIMARY KEY, prompt_id TEXT NOT NULL,
  session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  project_id UUID REFERENCES public.projects(id) ON DELETE SET NULL, llm_name TEXT NOT NULL,
  brand_mention_score REAL, position_score REAL, description_richness_score REAL,
  keyword_strength_score REAL, total_score REAL, normalized_visibility REAL,
  average_positioning REAL, weighted_score REAL, brand_position INTEGER,
  total_items INTEGER, timestamp TEXT NOT NULL
);
CREATE TABLE public.competitors (
  id SERIAL PRIMARY KEY, session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  competitor_name TEXT NOT NULL, rank INTEGER
);
CREATE TABLE public.share_of_voice (
  id SERIAL PRIMARY KEY, session_id TEXT NOT NULL REFERENCES public.analysis_sessions(session_id),
  brand_name TEXT NOT NULL, normalized_visibility REAL, average_positioning REAL,
  weighted_score REAL, rank INTEGER, timestamp TEXT NOT NULL
);
CREATE TABLE public.saved_prompts (
  id SERIAL PRIMARY KEY, brand_name TEXT NOT NULL, product_name TEXT,
  prompts_json JSONB NOT NULL, timestamp TEXT NOT NULL, UNIQUE(brand_name, product_name)
);
CREATE TABLE public.monitored_prompts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  prompt_text TEXT NOT NULL, is_active BOOLEAN DEFAULT TRUE, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE public.monitored_competitors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE public.daily_brand_metrics (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  llm_name TEXT NOT NULL, date DATE NOT NULL DEFAULT CURRENT_DATE,
  visibility_score REAL DEFAULT 0, avg_position REAL, mention_count INTEGER DEFAULT 0,
  total_prompts INTEGER DEFAULT 0, citation_count INTEGER, session_ids TEXT[] DEFAULT '{}',
  updated_at TIMESTAMPTZ DEFAULT now(), UNIQUE(project_id, llm_name, date)
);
CREATE TABLE public.payment_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID NOT NULL REFERENCES public.users(id),
  user_email TEXT, razorpay_order_id TEXT NOT NULL, razorpay_payment_id TEXT NOT NULL UNIQUE,
  razorpay_signature TEXT NOT NULL, plan_name TEXT NOT NULL, billing_cycle TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'verified', subscription_end TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_analysis_sessions_user_id ON public.analysis_sessions(user_id);
CREATE INDEX idx_analysis_sessions_project_id ON public.analysis_sessions(project_id);
CREATE INDEX idx_projects_scheduler ON public.projects(is_active, sync_status, last_sync_at);
CREATE INDEX idx_daily_brand_metrics_proj_date ON public.daily_brand_metrics(project_id, date);

-- The application uses its own authentication. Deny direct public API access;
-- a backend-only privileged Supabase key is needed for these tables.
DO $$ DECLARE t TEXT; BEGIN
  FOREACH t IN ARRAY ARRAY['users','projects','analysis_sessions','cohorts','prompts_cohort_mapping',
    'llm_responses','scoring_results','competitors','share_of_voice','saved_prompts',
    'monitored_prompts','monitored_competitors','daily_brand_metrics','payment_transactions'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
  END LOOP;
END $$;
GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  public.users, public.projects, public.analysis_sessions, public.cohorts,
  public.prompts_cohort_mapping, public.llm_responses, public.scoring_results,
  public.competitors, public.share_of_voice, public.saved_prompts,
  public.monitored_prompts, public.monitored_competitors, public.daily_brand_metrics,
  public.payment_transactions TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.cohorts_id_seq, public.prompts_cohort_mapping_id_seq,
  public.llm_responses_id_seq, public.scoring_results_id_seq, public.competitors_id_seq,
  public.share_of_voice_id_seq, public.saved_prompts_id_seq TO service_role;
COMMIT;
