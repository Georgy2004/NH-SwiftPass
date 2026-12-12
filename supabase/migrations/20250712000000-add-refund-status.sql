-- Add 'REFUND' status to booking_status enum (only if it doesn't exist)
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'booking_status' AND typarray::regtype::text LIKE '%REFUND%') THEN
        ALTER TYPE public.booking_status ADD VALUE 'REFUND';
    END IF;
END $$;

-- Add admin_processed column to bookings table if it doesn't exist
ALTER TABLE public.bookings ADD COLUMN IF NOT EXISTS admin_processed BOOLEAN DEFAULT FALSE;

-- Add refund_amount column to track refund amounts if it doesn't exist
ALTER TABLE public.bookings ADD COLUMN IF NOT EXISTS refund_amount DECIMAL(8,2) DEFAULT 0.00;

-- Add refund_processed_at column to track when refund was processed if it doesn't exist
ALTER TABLE public.bookings ADD COLUMN IF NOT EXISTS refund_processed_at TIMESTAMP WITH TIME ZONE;

-- Add refund_processed_by column to track which admin processed the refund if it doesn't exist
ALTER TABLE public.bookings ADD COLUMN IF NOT EXISTS refund_processed_by UUID REFERENCES public.profiles(id);

-- Update existing completed bookings to have admin_processed = false (only if not already set)
UPDATE public.bookings 
SET admin_processed = FALSE 
WHERE status = 'completed' AND (admin_processed IS NULL OR admin_processed = FALSE);

-- Ensure all existing bookings have the new columns with proper defaults
UPDATE public.bookings 
SET 
    admin_processed = COALESCE(admin_processed, FALSE),
    refund_amount = COALESCE(refund_amount, 0.00)
WHERE admin_processed IS NULL OR refund_amount IS NULL; 