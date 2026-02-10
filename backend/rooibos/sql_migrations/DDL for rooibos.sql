ALTER TABLE public."user" ADD referral_code varchar(10) NOT NULL;

ALTER TABLE public."user" ADD referrer_code varchar(10) NULL;

ALTER TABLE public."user" ADD is_manager varchar DEFAULT false NOT NULL;

ALTER TABLE public."user" ADD description text NULL;

ALTER TABLE public.chat ADD folder_id text NULL;

ALTER TABLE public.chat ADD business_registration_number text NULL;