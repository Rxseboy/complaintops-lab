import { defineConfig } from '@playwright/test';

const baseURL = process.env.BASE_URL;
const projectName = baseURL ? 'docker' : 'static';

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: baseURL ?? 'http://127.0.0.1:4174',
    viewport: { width: 1440, height: 1000 },
    trace: 'retain-on-failure',
  },
  projects: [{ name: projectName }],
  webServer: baseURL
    ? undefined
    : {
        command: 'npm run preview -- --host 127.0.0.1 --port 4174 --strictPort',
        url: 'http://127.0.0.1:4174',
        reuseExistingServer: true,
        timeout: 60_000,
      },
});
