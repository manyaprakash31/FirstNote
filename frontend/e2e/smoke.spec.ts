import { expect, test } from "@playwright/test";

const MAILPIT_API = process.env.MAILPIT_URL || "http://127.0.0.1:8025";
const SCREENSHOT_DIR = process.env.E2E_SCREENSHOT_DIR;

test("full isolated session flow: sample profile -> rank -> drawer composer -> edit preservation -> Escape focus return -> Mailpit Text -> receipt -> Track deep-link refresh -> Session 2 isolated", async ({
  browser,
  request,
}) => {
  const ctx1 = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  const page = await ctx1.newPage();

  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => consoleErrors.push(err.message));

  await page.goto("/");

  // 1. Fresh session starts with quick-start actions on Discover and no persistent Test Inbox badge in header
  await expect(page.getByRole("heading", { name: /Discover Founders/i })).toBeVisible();
  await expect(page.locator("header")).not.toContainText(/Test Inbox:/i);
  await expect(page.getByRole("button", { name: /Try sample profile/i })).toBeVisible();

  if (SCREENSHOT_DIR) {
    await page.screenshot({ path: `${SCREENSHOT_DIR}/01-discover-fresh-desktop.png`, fullPage: true });
  }

  // Click Try sample profile, then confirm before matching
  await page.getByRole("button", { name: /Try sample profile/i }).click();
  await expect(page.getByRole("button", { name: /Confirm & Rank Founders/i })).toBeVisible();
  await page.getByRole("button", { name: /Confirm & Rank Founders/i }).click();

  await expect(page.getByText(/14 verified Indian startups/i)).toBeVisible();

  // Select SigNoz row
  const signozRow = page.locator("tbody tr", { hasText: "SigNoz" }).first();
  await signozRow.click();

  const detailPanel = page.getByLabel("Founder detail");
  await expect(detailPanel).toContainText("Ankit Nayan");

  // 2. Open composer side drawer from button beside founder heading
  const draftBtn = page.getByRole("button", { name: /Draft email/i });
  await draftBtn.click();

  const drawer = page.getByRole("dialog", { name: /Ankit Nayan/i });
  await expect(drawer).toBeVisible();

  const customSubject = `Backend engineering at SigNoz [${Date.now()}]`;
  const customBody =
    "Hi Ankit,\n\nSigNoz's OpenTelemetry pipeline caught my attention because I work with Python and OpenTelemetry.\n\nI'm a Backend Software Engineer (previously at Gojek and Freshworks; IIT Bombay). Would you be open to a 15-minute call next week?\n\nBest,\nAarav Kulkarni";
  await drawer.getByLabel("Subject", { exact: true }).fill(customSubject);
  await drawer.getByLabel("Plain-Text Email Body", { exact: true }).fill(customBody);

  if (SCREENSHOT_DIR) {
    await page.screenshot({ path: `${SCREENSHOT_DIR}/02-discover-drawer-desktop.png` });
  }

  // 3. Close drawer with Escape -> focus returns to Continue draft button!
  await page.keyboard.press("Escape");
  await expect(drawer).toHaveCount(0);
  const continueBtn = page.getByRole("button", { name: /Continue draft/i });
  await expect(continueBtn).toBeFocused();

  // 4. Switch to another founder (Last9) and switch back -> manual edits are preserved!
  await page.locator("tbody tr", { hasText: "Last9" }).first().click();
  await expect(detailPanel).toContainText("Nishant Modak");
  await page.locator("tbody tr", { hasText: "SigNoz" }).first().click();
  await page.getByRole("button", { name: /Continue draft/i }).click();

  const reopenedDrawer = page.getByRole("dialog", { name: /Ankit Nayan/i });
  await expect(reopenedDrawer.getByLabel("Subject", { exact: true })).toHaveValue(customSubject);
  await expect(reopenedDrawer.getByLabel("Plain-Text Email Body", { exact: true })).toHaveValue(customBody);

  // 5. Confirm review & send test email
  await reopenedDrawer.getByRole("checkbox").check();
  await reopenedDrawer.getByRole("button", { name: /Send Test Email/i }).click();
  await expect(reopenedDrawer).toContainText("Test email accepted by SMTP");

  // 6. Verify exact Mailpit Text body
  const mpResp = await request.get(`${MAILPIT_API}/api/v1/messages`);
  expect(mpResp.ok()).toBeTruthy();
  const mpData = await mpResp.json();
  const matchedSummary = (mpData.messages || []).find(
    (m: { Subject: string }) => m.Subject === customSubject
  );
  expect(matchedSummary).toBeTruthy();

  const detailMsgResp = await request.get(`${MAILPIT_API}/api/v1/message/${matchedSummary.ID}`);
  expect(detailMsgResp.ok()).toBeTruthy();
  const detailMsg = await detailMsgResp.json();
  expect(detailMsg.Text.replace(/\r\n/g, "\n").trim()).toBe(customBody.trim());

  // 7. Navigate to Track, reload directly on /track deep link, view receipt, and save notes
  await reopenedDrawer.getByRole("button", { name: /View in Track/i }).click();
  await expect(page).toHaveURL(/\/track$/);
  await page.reload();
  await expect(page.getByRole("heading", { name: /Outreach Track/i })).toBeVisible();
  await expect(page.locator("table")).toContainText(customSubject);
  await expect(page.locator("table")).toContainText("Test Sent");
  await expect(page.locator("table")).toContainText("IST");

  // Open read-only receipt modal
  await page.getByRole("button", { name: /View Receipt/i }).first().click();
  const receiptDialog = page.getByRole("dialog", { name: /Test-Send Receipt/i });
  await expect(receiptDialog).toBeVisible();
  await expect(receiptDialog).toContainText(customSubject);

  if (SCREENSHOT_DIR) {
    await page.screenshot({ path: `${SCREENSHOT_DIR}/03-receipt-modal-desktop.png` });
  }

  await page.keyboard.press("Escape");
  await expect(receiptDialog).toHaveCount(0);

  await page.getByLabel("Outcome for SigNoz").first().selectOption("Ready for Manual Send");
  await page.getByLabel("Notes for SigNoz").first().fill("Verified receipt and Mailpit Text.");
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page.getByText(/Saved outcome and notes for SigNoz/i)).toBeVisible();

  await page.reload();
  await expect(page.getByLabel("Outcome for SigNoz").first()).toHaveValue("Ready for Manual Send");
  await expect(page.getByLabel("Notes for SigNoz").first()).toHaveValue("Verified receipt and Mailpit Text.");

  // 8. Second fresh browser context must NOT see Session 1's profile, drafts, or Track history!
  const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  const page2 = await ctx2.newPage();
  await page2.goto("/track");
  await expect(page2.getByRole("heading", { name: /Outreach Track/i })).toBeVisible();
  await expect(page2.getByText(/No outreach drafts or test sends recorded in this browser session yet/i)).toBeVisible();
  await expect(page2.locator("body")).not.toContainText(customSubject);

  await page2.goto("/profile");
  await expect(page2.getByLabel("Full Name *")).toHaveValue("");

  expect(consoleErrors).toEqual([]);
  await ctx1.close();
  await ctx2.close();
});

test("mobile layout renders full-screen composer drawer without horizontal overflow", async ({
  browser,
}) => {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const page = await ctx.newPage();
  await page.goto("/");

  await page.getByRole("button", { name: /Try sample profile/i }).click();
  await page.getByRole("button", { name: /Confirm & Rank Founders/i }).click();

  const hasOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth
  );
  expect(hasOverflow).toBe(false);

  await page.getByRole("button", { name: /Draft email/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();

  if (SCREENSHOT_DIR) {
    await page.screenshot({ path: `${SCREENSHOT_DIR}/04-mobile-drawer.png` });
  }

  await ctx.close();
});
