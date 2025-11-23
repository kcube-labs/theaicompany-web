import { NextResponse } from 'next/server';
import { getSupabaseAdmin } from '@/lib/supabase';
import type { UseCase } from '@/lib/types';

export async function GET(request: Request) {
  try {
    // Check if Supabase is configured
    if (!process.env.NEXT_PUBLIC_SUPABASE_URL || !process.env.SUPABASE_SERVICE_ROLE_KEY) {
      return NextResponse.json(
        { error: 'Supabase configuration is missing. Please set NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env.local' },
        { status: 500 }
      );
    }

    const { searchParams } = new URL(request.url);
    const search = searchParams.get('search') || '';
    const industry = searchParams.get('industry') || '';

    const supabase = getSupabaseAdmin();
    let query = supabase.from('use_cases').select('*');

    // Apply industry filter
    if (industry && industry !== 'All') {
      query = query.eq('industry', industry);
    }

    // Apply search filter
    if (search) {
      const searchLower = search.toLowerCase();
      query = query.or(
        `use_case.ilike.%${searchLower}%,account.ilike.%${searchLower}%,description.ilike.%${searchLower}%`
      );
    }

    // Order by industry, then by account
    query = query.order('industry', { ascending: true }).order('account', { ascending: true });

    const { data, error } = await query;

    if (error) {
      console.error('Supabase error:', error);
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    return NextResponse.json({ useCases: data || [] });
  } catch (error: any) {
    console.error('API error:', error);
    return NextResponse.json({ error: error.message || 'Internal server error' }, { status: 500 });
  }
}

