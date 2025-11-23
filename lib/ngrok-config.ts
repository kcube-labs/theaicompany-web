import { readFileSync } from 'fs';
import { join } from 'path';

export interface NgrokConfig {
  accounts: {
    [key: string]: {
      email: string;
      authtoken: string;
      api_key?: string;
      api_key_id?: string;
      user_id?: string;
    };
  };
  active_account: string;
  domains?: {
    dev?: string;
    prod?: string;
  };
  tunnel_url?: string;
  resend_webhook_id?: string;
  webhook_endpoint?: string;
}

export function getNgrokConfig(): NgrokConfig | null {
  try {
    const configPath = join(process.cwd(), 'ngrok.config.json');
    const configContent = readFileSync(configPath, 'utf-8');
    return JSON.parse(configContent) as NgrokConfig;
  } catch (error) {
    console.error('Error reading ngrok.config.json:', error);
    return null;
  }
}

export function getNgrokAuthToken(): string | null {
  const config = getNgrokConfig();
  if (!config) return null;

  const activeAccount = config.accounts[config.active_account];
  return activeAccount?.authtoken || null;
}

export function getNgrokDomain(environment: 'dev' | 'prod' = 'prod'): string | null {
  const config = getNgrokConfig();
  if (!config) return null;

  // Check domains object first
  if (config.domains?.[environment]) {
    return config.domains[environment];
  }

  // Fallback to tunnel_url if it matches the requested environment
  if (config.tunnel_url) {
    const url = config.tunnel_url;
    if (environment === 'dev' && url.includes('dev')) {
      return url.replace('https://', '').replace('http://', '');
    }
    if (environment === 'prod' && url.includes('prod')) {
      return url.replace('https://', '').replace('http://', '');
    }
  }

  return null;
}

export function getNgrokApiKey(): string | null {
  const config = getNgrokConfig();
  if (!config) return null;

  const activeAccount = config.accounts[config.active_account];
  return activeAccount?.api_key || null;
}


