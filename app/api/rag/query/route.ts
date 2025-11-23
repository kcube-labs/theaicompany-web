import { NextResponse } from 'next/server';

export async function POST(request: Request) {
  try {
    const RAG_SERVICE_URL = process.env.RAG_SERVICE_URL || 'https://rag.kcube-consulting.com';
    const RAG_API_KEY = process.env.RAG_API_KEY;

    if (!RAG_SERVICE_URL) {
      return NextResponse.json(
        { error: 'RAG_SERVICE_URL not configured' },
        { status: 500 }
      );
    }

    const body = await request.json();
    const { query, collections, top_k } = body;

    if (!query) {
      return NextResponse.json({ error: 'Query is required' }, { status: 400 });
    }

    // Remove any client-supplied API key
    const cleanBody = {
      query,
      collections: collections || ['case_studies', 'services', 'faqs'],
      top_k: top_k || 6,
    };

    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    if (RAG_API_KEY) {
      headers['x-api-key'] = RAG_API_KEY;
      headers['authorization'] = `Bearer ${RAG_API_KEY}`;
    }

    const response = await fetch(`${RAG_SERVICE_URL}/rag/query`, {
      method: 'POST',
      headers,
      body: JSON.stringify(cleanBody),
    });

    if (!response.ok) {
      const errorText = await response.text();
      console.error('RAG service error:', errorText);
      return NextResponse.json(
        { error: 'RAG service unavailable', details: errorText },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error: any) {
    console.error('RAG proxy error:', error);
    return NextResponse.json(
      { error: 'Failed to query RAG service', details: error.message },
      { status: 500 }
    );
  }
}


