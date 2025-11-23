import { spawn } from 'child_process';
import { getNgrokConfig, getNgrokAuthToken, getNgrokDomain } from '../lib/ngrok-config';

const environment = (process.env.NGROK_ENV as 'dev' | 'prod') || 'prod';
const port = process.env.PORT || '3000';

async function startNgrok() {
  const config = getNgrokConfig();
  if (!config) {
    console.error('❌ ngrok.config.json not found');
    process.exit(1);
  }

  const authToken = getNgrokAuthToken();
  if (!authToken) {
    console.error('❌ ngrok auth token not found');
    process.exit(1);
  }

  // Get domain for the environment
  const domain = getNgrokDomain(environment);
  if (!domain) {
    console.error(`❌ ngrok ${environment} domain not found in config`);
    process.exit(1);
  }

  console.log(`🚀 Starting ngrok tunnel for ${environment} environment`);
  console.log(`📡 Domain: ${domain}`);
  console.log(`🔌 Port: ${port}`);

  // Set ngrok auth token
  process.env.NGROK_AUTHTOKEN = authToken;

  // Build ngrok command
  const args = ['http', port, '--domain', domain, '--log', 'stdout'];

  console.log(`\n>>> ngrok ${args.join(' ')}\n`);

  // Start ngrok
  const ngrok = spawn('ngrok', args, {
    stdio: 'inherit',
    shell: true,
  });

  ngrok.on('error', (error) => {
    console.error('❌ Failed to start ngrok:', error);
    process.exit(1);
  });

  ngrok.on('exit', (code) => {
    if (code !== 0) {
      console.error(`❌ ngrok exited with code ${code}`);
      process.exit(code || 1);
    }
  });

  // Handle graceful shutdown
  process.on('SIGINT', () => {
    console.log('\n\n🛑 Stopping ngrok...');
    ngrok.kill();
    process.exit(0);
  });

  process.on('SIGTERM', () => {
    console.log('\n\n🛑 Stopping ngrok...');
    ngrok.kill();
    process.exit(0);
  });
}

startNgrok().catch((error) => {
  console.error('❌ Error:', error);
  process.exit(1);
});


