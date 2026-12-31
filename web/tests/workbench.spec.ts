import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test, type Page } from '@playwright/test';

const SHOTS = resolve(process.cwd(), '../docs/screenshots');
mkdirSync(SHOTS, { recursive: true });

function track(page: Page) {
  const errors: string[] = [];
  const external: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text());
  });
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (req) => {
    const url = req.url();
    if (url.startsWith('data:') || url.startsWith('blob:')) return;
    try {
      const u = new URL(url);
      if (!['127.0.0.1', 'localhost'].includes(u.hostname)) external.push(url);
    } catch {
      external.push(url);
    }
  });
  return { errors, external };
}

const VIEWS = [
  { id: 'triage', shot: '01-triage-workbench.png' },
  { id: 'evidence', shot: '02-evidence-card.png' },
  { id: 'duplicates', shot: '03-duplicate-inspector.png' },
  { id: 'metrics', shot: '04-metrics-calibration.png' },
  { id: 'errors', shot: '05-error-gallery.png' },
  { id: 'cards', shot: '06-data-model-cards.png' },
] as const;

test('all six views render, navigate by hash, persist banner and disclaimer, and stay offline', async ({ page }) => {
  const t = track(page);
  await page.goto('/');
  await expect(page.getByTestId('vintage-banner')).toBeVisible();
  await expect(page.getByTestId('vintage-banner')).toContainText('Historical benchmark');
  await expect(page.getByTestId('vintage-banner')).toContainText('no automated adverse decisions');
  await expect(page.getByTestId('footer-disclaimer')).toBeVisible();
  await expect(page.getByTestId('footer-disclaimer')).toContainText('Disclaimer');

  for (const view of VIEWS) {
    await page.getByTestId(`nav-${view.id}`).click();
    await expect(page).toHaveURL(new RegExp(`#${view.id}$`));
    await expect(page.getByTestId(`nav-${view.id}`)).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('main h1')).toBeVisible();
    await expect(page.getByTestId('vintage-banner')).toBeVisible();
    await expect(page.getByTestId('footer-disclaimer')).toBeVisible();
    const headings = await page.locator('main h1').count();
    expect(headings).toBe(1);
    await page.screenshot({ path: resolve(SHOTS, view.shot), fullPage: true });
  }
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('triage: search, filters, sort, selection, and detail panel', async ({ page }) => {
  const t = track(page);
  await page.goto('/#triage');
  const rows = page.locator('[data-testid="case-table"] tbody tr');
  await expect(rows.first()).toBeVisible();
  const total = await rows.count();
  expect(total).toBeGreaterThanOrEqual(80);
  expect(total).toBeLessThanOrEqual(120);

  const firstRow = rows.first();
  const firstTestId = await firstRow.getAttribute('data-testid');
  const firstId = (firstTestId ?? '').replace('case-row-', '');
  expect(firstId).toMatch(/^demo-\d{3}$/);
  await firstRow.locator('.case-id-button').click();
  await expect(page.getByTestId('case-detail')).toContainText(firstId);
  await expect(page.getByTestId('selected-meta')).toContainText(firstId);
  await expect(page.getByTestId('case-detail')).toContainText('Redacted narrative excerpt');

  await page.getByLabel('Filter by risk band').selectOption('high');
  const filteredCount = await rows.count();
  expect(filteredCount).toBeGreaterThan(0);
  const bandTexts = await rows.locator('td:nth-child(4)').allTextContents();
  expect(bandTexts.every((b) => b.trim() === 'High')).toBe(true);
  await expect(page.locator('.filter-summary')).toContainText(`Showing ${filteredCount} of ${total}`);

  await page.getByLabel('Search demo cases').fill('zzzz-no-such-complaint-zzzz');
  await expect(page.getByText('No demo cases match these filters')).toBeVisible();
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(rows).toHaveCount(total);

  await page.getByLabel('Filter by risk band').selectOption('all');
  await page.getByLabel('Sort demo cases').selectOption('prob_desc');
  const scores = await rows.locator('td:nth-child(3)').allTextContents();
  const numeric = scores.map((s) => Number.parseFloat(s.replace('%', '')));
  const sortedDesc = [...numeric].sort((a, b) => b - a);
  expect(numeric).toEqual(sortedDesc);

  await page.getByLabel('Sort demo cases').selectOption('prob_asc');
  const ascScores = (await rows.locator('td:nth-child(3)').allTextContents()).map((s) => Number.parseFloat(s.replace('%', '')));
  expect(ascScores).toEqual([...ascScores].sort((a, b) => a - b));

  await page.getByLabel('Filter by product').selectOption({ index: 1 });
  await expect(rows.first()).toBeVisible();
  await page.getByRole('button', { name: 'Reset filters' }).click();
  await expect(rows).toHaveCount(total);

  const evidenceButton = page.getByRole('button', { name: 'Open evidence card' });
  if ((await evidenceButton.count()) > 0) {
    await evidenceButton.click();
    await expect(page).toHaveURL(/#evidence$/);
    await expect(page.getByTestId('narrative-excerpt')).toBeVisible();
  }
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('evidence: extracted fields, exact-span highlights, and gold comparison', async ({ page }) => {
  const t = track(page);
  await page.goto('/#evidence');
  await expect(page.locator('main h1')).toContainText('Grounded');
  const select = page.getByLabel('Select a case with LLM evidence');
  if ((await select.count()) === 0) {
    await expect(page.getByText('No LLM evidence cases are included in this demo export')).toBeVisible();
  } else {
    const options = await select.locator('option').count();
    expect(options).toBeGreaterThan(0);
    await expect(page.getByTestId('narrative-excerpt')).toBeVisible();
    await expect(page.locator('mark.span-mark').first()).toBeVisible();
    await expect(page.getByTestId('gold-table')).toBeVisible();
    await expect(page.getByText('Verification pipeline')).toBeVisible();
    const firstValue = await select.inputValue();
    if (options > 1) {
      const secondValue = await select.locator('option').nth(1).getAttribute('value');
      await select.selectOption(secondValue ?? '');
      await expect(select).toHaveValue(secondValue ?? '');
      expect(secondValue).not.toBe(firstValue);
    }
    const unsupported = page.getByTestId('unsupported-fields');
    if ((await unsupported.count()) > 0) {
      await expect(unsupported).toBeVisible();
    }
  }
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('duplicates: pair evaluation, cluster cards, and advisory navigation', async ({ page }) => {
  const t = track(page);
  await page.goto('/#duplicates');
  await expect(page.getByTestId('dup-eval-table')).toBeVisible();
  await expect(page.getByTestId('dup-eval-table')).toContainText('Exact + MiniLM hybrid');
  await expect(page.getByTestId('dup-eval-table')).toContainText('Exact-hash only');
  await expect(page.getByText('Templates are loud; they are not automatically fraudulent.')).toBeVisible();
  await expect(page.getByText('never auto-reject', { exact: false }).first()).toBeVisible();
  const clusters = page.locator('.cluster-card');
  if ((await clusters.count()) > 0) {
    await expect(clusters.first()).toBeVisible();
    const memberButton = clusters.first().locator('.cluster-member');
    const memberId = (await memberButton.first().locator('.case-id-button').textContent())?.trim() ?? '';
    await memberButton.first().click();
    await expect(page).toHaveURL(/#triage$/);
    await expect(page.getByTestId('case-detail')).toContainText(memberId);
  } else {
    await expect(page.getByTestId('cluster-list')).toContainText('No near-duplicate clusters');
  }
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('metrics: gate ledger G1-G9, charts, model comparison, negative AI result, slices', async ({ page }) => {
  const t = track(page);
  await page.goto('/#metrics');
  await expect(page.getByTestId('gate-ledger')).toBeVisible();
  for (let i = 1; i <= 9; i++) {
    await expect(page.getByTestId(`gate-G${i}`)).toBeVisible();
  }
  await expect(page.getByTestId('gate-G4')).toContainText('FAIL');
  await expect(page.getByText('G4a fails', { exact: false })).toBeVisible();
  await expect(page.getByTestId('model-comparison')).toContainText('MiniLM+logistic head');
  await expect(page.getByTestId('model-comparison')).toContainText('TF-IDF + logistic');
  await expect(page.getByTestId('reliability-chart')).toBeVisible();
  await expect(page.getByTestId('risk-coverage-chart')).toBeVisible();
  await expect(page.getByTestId('reliability-chart').locator('svg')).toBeVisible();
  await expect(page.getByTestId('reliability-chart').locator('.chart-data')).toBeVisible();
  await page.getByTestId('reliability-chart').locator('summary').click();
  await expect(page.getByTestId('reliability-chart').locator('table')).toBeVisible();

  const sliceSelect = page.getByLabel('Select slice dataset');
  const optionCount = await sliceSelect.locator('option').count();
  expect(optionCount).toBeGreaterThan(0);
  await expect(page.getByTestId('slice-table').locator('tbody tr').first()).toBeVisible();
  if (optionCount > 1) {
    const val = await sliceSelect.locator('option').nth(1).getAttribute('value');
    await sliceSelect.selectOption(val ?? '');
    await expect(page.getByTestId('slice-table').locator('tbody tr').first()).toBeVisible();
  }
  const dimSelect = page.getByLabel('Filter slice dimension');
  const dims = await dimSelect.locator('option').count();
  if (dims > 1) {
    const dval = await dimSelect.locator('option').nth(1).getAttribute('value');
    await dimSelect.selectOption(dval ?? '');
    await expect(page.getByTestId('slice-table').locator('tbody tr').first()).toBeVisible();
  }
  await expect(page.getByText('Ablations A1–A9')).toBeVisible();
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('error gallery: filters, historical context, and cross-view navigation', async ({ page }) => {
  const t = track(page);
  await page.goto('/#errors');
  await expect(page.locator('main h1')).toContainText('Errors are the product lesson');
  const fpChip = page.getByRole('button', { name: /False positives/ });
  await fpChip.click();
  await expect(fpChip).toHaveAttribute('aria-pressed', 'true');
  const cards = page.locator('.error-card');
  const fpCount = await cards.count();
  expect(fpCount).toBeGreaterThan(0);
  await expect(cards.first()).toContainText('Historical:');
  await cards.first().getByRole('button', { name: 'Open in Triage' }).click();
  await expect(page).toHaveURL(/#triage$/);
  await expect(page.getByTestId('case-detail')).toBeVisible();

  await page.goto('/#errors');
  const fnChip = page.getByRole('button', { name: /False negatives/ });
  await fnChip.click();
  await expect(fnChip).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.error-card').first()).toContainText(/false negatives matter/i);

  const extChip = page.getByRole('button', { name: /Extraction failures/ });
  await extChip.click();
  const extCards = page.locator('.error-card');
  const extBadgeCount = await extChip.locator('.chip-count').textContent();
  const extExpected = Number.parseInt(extBadgeCount ?? '0', 10);
  if (extExpected === 0) {
    await expect(page.getByText('No cases in this error category')).toBeVisible();
  } else {
    expect(await extCards.count()).toBe(extExpected);
  }
  const dupChip = page.getByRole('button', { name: /Template \/ duplicate edges/ });
  await dupChip.click();
  expect(await page.locator('.error-card').count()).toBeGreaterThan(0);
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('cards: data card, model card, split audit, limitations, licenses, reproducibility', async ({ page }) => {
  const t = track(page);
  await page.goto('/#cards');
  await expect(page.getByText('Data card · pinned CFPB snapshot')).toBeVisible();
  await expect(page.getByText('Model card · structured triage score')).toBeVisible();
  await expect(page.getByText('Known limitations')).toBeVisible();
  await expect(page.getByText('Non-claims')).toBeVisible();
  await expect(page.getByTestId('split-table')).toContainText('Train');
  await expect(page.getByTestId('split-table')).toContainText('Validation');
  await expect(page.getByTestId('split-table')).toContainText('Test');
  await expect(page.getByText('no CFPB endorsement implied', { exact: false }).first()).toBeVisible();
  await expect(page.getByText('Reproduce & verify (offline CPU)')).toBeVisible();
  await expect(page.locator('.command-block')).toContainText('Node 26');
  await expect(page.locator('.command-block')).toContainText('scripts/run_llm_extraction.py');
  await expect(page.getByText('DistilBERT fine-tune — not downloaded/not run')).toBeVisible();
  await expect(page.getByText('Qwen2.5-1.5B-Instruct GGUF Q4_K_M', { exact: false }).first()).toBeVisible();
  await expect(page.locator('a[href="./attribution.txt"]').first()).toBeVisible();
  expect(t.external).toEqual([]);
  expect(t.errors).toEqual([]);
});

test('keyboard: skip link focuses main, nav is reachable, focus outlines visible', async ({ page }) => {
  await page.goto('/#metrics');
  await expect(page.getByTestId('gate-ledger')).toBeVisible();
  await page.keyboard.press('Tab');
  const skip = page.locator('.skip-link');
  await expect(skip).toBeFocused();
  await expect(skip).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main-content')).toBeFocused();
  await expect(page).toHaveURL(/#metrics$/);
  await page.getByTestId('nav-cards').focus();
  await expect(page.getByTestId('nav-cards')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('nav-cards')).toHaveAttribute('aria-current', 'page');
  const outline = await page.getByTestId('nav-cards').evaluate((el) => getComputedStyle(el).outlineStyle);
  expect(outline).not.toBe('none');
});

test('mobile 375px: every view has no horizontal document overflow', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  for (const view of VIEWS) {
    await page.goto(`/#${view.id}`);
    await expect(page.locator('main h1')).toBeVisible();
    const overflow = await page.evaluate(() => ({
      doc: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
      win: window.innerWidth,
    }));
    expect(overflow.doc).toBeLessThanOrEqual(overflow.win + 1);
    expect(overflow.body).toBeLessThanOrEqual(overflow.win + 1);
    if (view.id === 'triage') {
      await page.screenshot({ path: resolve(SHOTS, '07-mobile-triage-375.png'), fullPage: false });
    }
  }
});

test('data load failure keeps banner/disclaimer visible and retry recovers', async ({ page }) => {
  const external: string[] = [];
  page.on('request', (req) => {
    try {
      const u = new URL(req.url());
      if (!['127.0.0.1', 'localhost'].includes(u.hostname)) external.push(req.url());
    } catch {
      external.push(req.url());
    }
  });
  await page.route('**/data/cases.json', (route) => route.abort());
  await page.goto('/#triage');
  await expect(page.getByTestId('error-state')).toBeVisible();
  await expect(page.getByTestId('vintage-banner')).toBeVisible();
  await expect(page.getByTestId('footer-disclaimer')).toBeVisible();
  await page.unroute('**/data/cases.json');
  await page.getByRole('button', { name: 'Retry loading data' }).click();
  await expect(page.getByTestId('case-table')).toBeVisible();
  expect(external).toEqual([]);
});
