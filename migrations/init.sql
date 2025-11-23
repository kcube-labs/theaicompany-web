-- Create use_cases table
CREATE TABLE IF NOT EXISTS use_cases (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  industry TEXT NOT NULL,
  account TEXT NOT NULL,
  use_case TEXT NOT NULL,
  stat TEXT NOT NULL,
  description TEXT NOT NULL,
  channel TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create website_contacts table (optional, for future use)
CREATE TABLE IF NOT EXISTS website_contacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  email TEXT NOT NULL,
  phone TEXT,
  message TEXT,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_use_cases_industry ON use_cases(industry);
CREATE INDEX IF NOT EXISTS idx_use_cases_account ON use_cases(account);
CREATE INDEX IF NOT EXISTS idx_website_contacts_email ON website_contacts(email);


