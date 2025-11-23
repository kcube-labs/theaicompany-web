export interface UseCase {
  id: string;
  Industry: string;
  Account: string;
  Use_Case: string;
  Stat: string;
  Description: string;
  Channel: string;
  created_at?: string;
}

export interface WebsiteContact {
  id?: string;
  name: string;
  email: string;
  phone?: string;
  message?: string;
  created_at?: string;
}

