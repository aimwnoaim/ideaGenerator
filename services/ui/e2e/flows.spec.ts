import { expect, test } from "@playwright/test";

const password = "IdeaProject-2026!";

async function createAccount(page: import("@playwright/test").Page) {
  const email = `idea-e2e-${Date.now()}-${Math.floor(Math.random() * 100000)}@example.com`;
  await page.route("**/config.json", route =>
    route.fulfill({ json: { apiBaseUrl: "/api" } }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: /create an account/i }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Register", exact: true }).click();
  await expect(page.getByRole("heading", { name: /make your next build/i })).toBeVisible({ timeout: 15000 });
  await page.getByRole("button", { name: /save profile/i }).click();
  await expect(page.getByRole("status")).toContainText("Profile saved", { timeout: 10000 });
}

test("full Validate run streams progress and renders an evidence-linked verdict", async ({ page }) => {
  await createAccount(page);
  await page.getByLabel("Idea", { exact: true }).fill(
    "A study planner that turns course deadlines into weekly plans for university students",
  );
  await page.getByRole("button", { name: /run validation/i }).click();
  await expect(page.getByRole("region", { name: "Live progress" })).toBeVisible({ timeout: 30000 });
  const card = page.getByRole("region", { name: "Verdict card" });
  await expect(card.getByRole("heading", {
    name: /^(GO|PIVOT|NO-GO|INSUFFICIENT EVIDENCE)$/,
  })).toBeVisible({ timeout: 180000 });
  await expect(card.locator(".dimension-list article")).toHaveCount(6);
  await expect(card.locator(".dimension-list a").first()).toHaveAttribute("href", /^https:\/\//);
});

test("full Discover run returns ranked ideas with verdict cards", async ({ page }) => {
  await createAccount(page);
  await page.getByRole("button", { name: "Discover", exact: true }).click();
  await page.getByLabel("Ideas to return").fill("1");
  await page.getByRole("button", { name: /discover ideas/i }).click();
  await expect(page.getByRole("heading", { name: /Ranked ideas|Not enough evidence yet/ })).toBeVisible({ timeout: 60000 });
  const result = page.getByRole("region", { name: /Ranked ideas|Discovery result/ });
  await expect(result).toBeVisible();
  const ranked = page.getByRole("heading", { name: "Ranked ideas" });
  const insufficient = page.getByRole("heading", { name: "Not enough evidence yet" });
  await expect(ranked.or(insufficient)).toBeVisible({ timeout: 180000 });
  if (await ranked.isVisible()) {
    await expect(result.locator("article").first().getByText(/GO|PIVOT|NO-GO|INSUFFICIENT EVIDENCE/)).toBeVisible();
  } else await expect(insufficient).toBeVisible();
});
