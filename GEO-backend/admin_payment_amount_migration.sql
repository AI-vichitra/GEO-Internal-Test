-- Amount is stored in the smallest currency unit (for example, paise for INR).
-- Historical values remain NULL unless independently verified.
BEGIN;
ALTER TABLE public.payment_transactions
  ADD COLUMN IF NOT EXISTS amount BIGINT,
  ADD COLUMN IF NOT EXISTS currency TEXT;
COMMIT;
