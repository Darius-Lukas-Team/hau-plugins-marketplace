const fs = require('fs'), path = require('path');

const load = name => { try { return require(require.resolve(name, { paths: [process.cwd(), __dirname] })); } catch { return null; } };
const pw = load('playwright') || load('playwright-core');
if (!pw) { console.error('Playwright is missing: run `npm install playwright` in this folder, then try again.'); process.exit(1); }

const SIZES = { portrait: [1080, 1350], landscape: [1600, 900], square: [1080, 1080] };
const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.woff2': 'font/woff2' };
const dataUri = file => `data:${MIME[path.extname(file).toLowerCase()] || 'application/octet-stream'};base64,${fs.readFileSync(file).toString('base64')}`;

(async () => {
  const post = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const words = (post.headline || '').trim().split(/\s+/).filter(Boolean).length;
  if (!words || words > 12) { console.error(`HEADLINE TOO LONG: ${words} words. Keep it to 12 or fewer and render again.`); process.exit(2); }
  const postDir = path.dirname(path.resolve(process.argv[2]));
  const existingPath = f => f && fs.existsSync(path.resolve(postDir, f)) ? path.resolve(postDir, f) : null;
  for (const key of ['logo', 'photo']) if (post[key] && !existingPath(post[key])) console.error(`No ${key} file at ${post[key]}: rendering without it.`);
  const bundled = path.join(__dirname, '..', 'assets', 'fonts');
  const fonts = { 400: post.fonts?.regular, 600: post.fonts?.semibold, 800: post.fonts?.bold };
  const faces = Object.entries(fonts).map(([weight, f]) =>
    `@font-face{font-family:"Brand";font-weight:${weight};src:url(${dataUri(existingPath(f) || path.join(bundled, `inter-latin-${weight}-normal.woff2`))}) format("woff2");}`).join('');

  const logo = existingPath(post.logo), photo = existingPath(post.photo);
  const data = { ...post, logo: logo && dataUri(logo), photo: photo && dataUri(photo) };
  const html = fs.readFileSync(path.join(__dirname, 'post.html'), 'utf8')
    .replace('<style id="fonts"></style>', `<style id="fonts">${faces}</style>`)
    .replace(/(<script id="post-data" type="application\/json">)[\s\S]*?(<\/script>)/, (_, a, b) => a + JSON.stringify(data).replace(/</g, '\\u003c') + b);
  const outStem = path.resolve(postDir, post.out || 'post');
  const htmlPath = `${outStem}.html`;
  fs.mkdirSync(path.dirname(htmlPath), { recursive: true });
  fs.writeFileSync(htmlPath, html);

  const browserCache = '/opt/pw-browsers';
  const scannedChrome = fs.existsSync(browserCache) ? fs.readdirSync(browserCache).map(d => path.join(browserCache, d, 'chrome-linux/chrome')).find(fs.existsSync) : null;
  const cachedChromium = path.join(browserCache, 'chromium');
  const executablePath = process.env.CHROMIUM || (fs.existsSync(cachedChromium) && fs.statSync(cachedChromium).isFile() ? cachedChromium : scannedChrome) || undefined;
  const browser = await pw.chromium.launch({ executablePath });
  let problems = 0;
  for (const size of post.sizes?.length ? post.sizes : ['portrait']) {
    const [width, height] = SIZES[size] || SIZES.portrait;
    const page = await browser.newPage({ viewport: { width, height } });
    page.on('pageerror', e => console.error('Template error: ' + e.message));
    await page.goto('file://' + htmlPath);
    await page.waitForFunction('window.ready === true', null, { timeout: 15000 });
    await page.waitForTimeout(600);
    const shot = `${outStem}-${size}.${photo ? 'jpg' : 'png'}`;
    await page.screenshot({ path: shot, ...(photo ? { type: 'jpeg', quality: 90 } : {}) });
    const fitted = await page.evaluate('window.fitted');
    const kb = Math.round(fs.statSync(shot).size / 1024);
    console.log(`${shot}  ${width}x${height}  ${kb} KB${fitted ? '' : '  HEADLINE TOO LONG: shorten it and render again'}${kb > 4800 ? '  FILE TOO BIG: use a smaller photo' : ''}`);
    if (!fitted || kb > 4800) problems++;
    await page.close();
  }
  await browser.close();
  fs.unlinkSync(htmlPath);
  process.exit(problems ? 2 : 0);
})().catch(e => { console.error('Rendering failed: ' + e.message); process.exit(1); });
