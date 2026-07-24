import { test, expect, Page } from "@playwright/test";

// Démo narrée de l'interface web de l'Atelier RAG.
// Playwright enregistre la vidéo (voir playwright.config.ts → use.video).
// E2E_HUMAN=1 ralentit le rythme (cadence « Human » pour une vidéo lisible).

const HUMAN = !!process.env.E2E_HUMAN;
const beat = (ms: number) => Math.round(HUMAN ? ms * 1.5 : ms);

async function setupOverlay(page: Page) {
  await page.addStyleTag({
    content: `
      #demo-narration {
        position: fixed; top: 22px; left: 50%;
        transform: translateX(-50%) translateY(-14px);
        z-index: 99999; max-width: 760px; padding: 14px 24px; border-radius: 14px;
        font: 600 16.5px/1.45 -apple-system, "Segoe UI", Roboto, sans-serif;
        color: #fff; text-align: center;
        background: linear-gradient(135deg, rgba(59,130,246,.96), rgba(139,92,246,.96));
        box-shadow: 0 18px 50px rgba(0,0,0,.5); backdrop-filter: blur(4px);
        opacity: 0; transition: opacity .4s ease, transform .4s ease; pointer-events: none;
      }
      #demo-narration.show { opacity: 1; transform: translateX(-50%) translateY(0); }
    `,
  });
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.id = "demo-narration";
    document.body.appendChild(d);
  });
}

async function narrate(page: Page, text: string, hold = 1700) {
  await page.evaluate((t) => {
    const d = document.getElementById("demo-narration")!;
    d.textContent = t;
    d.classList.add("show");
  }, text);
  await page.waitForTimeout(beat(hold));
}

async function hideNarration(page: Page) {
  await page.evaluate(() =>
    document.getElementById("demo-narration")?.classList.remove("show")
  );
  await page.waitForTimeout(beat(350));
}

async function askQuestion(page: Page, question: string, topK: number) {
  const box = page.locator("#question");
  await box.click();
  await box.fill("");
  await box.pressSequentially(question, { delay: HUMAN ? 42 : 22 });

  // Règle le curseur du nombre de morceaux de contexte (top_k).
  await page.evaluate((k) => {
    const r = document.getElementById("topk") as HTMLInputElement;
    r.value = String(k);
    r.dispatchEvent(new Event("input", { bubbles: true }));
  }, topK);
  await page.waitForTimeout(beat(450));

  await page.locator("#ask").click();
  // Les sources arrivent en premier (flux NDJSON), puis la réponse se rédige.
  await expect(page.locator("#sources .src").first()).toBeVisible({ timeout: 30_000 });
  // Fin de génération : le bouton est réactivé.
  await expect(page.locator("#ask")).toBeEnabled({ timeout: 60_000 });
  await page.waitForTimeout(beat(1100));
}

test("Démo — Atelier RAG", async ({ page }) => {
  test.setTimeout(180_000);

  await page.goto("/");
  await setupOverlay(page);

  // Attendre que l'interface soit prête (badge moteur + dépôt chargés).
  await expect(page.locator("#badge")).not.toHaveText("…", { timeout: 15_000 });
  await page.waitForFunction(() => {
    const s = document.getElementById("repo") as HTMLSelectElement | null;
    return !!s && !!s.value && s.value !== "chargement…";
  }, { timeout: 15_000 });

  await narrate(page, "Atelier RAG — interroger un dépôt de code en langage naturel", 2200);
  await narrate(page, "100 % local : FastAPI · PostgreSQL + pgvector · Ollama", 2000);
  await hideNarration(page);

  await narrate(page, "On choisit le dépôt indexé, puis on pose une question", 1900);
  await hideNarration(page);
  await askQuestion(page, "À quoi sert ce projet et quels sont les fichiers principaux ?", 5);

  await narrate(page, "La réponse cite ses sources : les fichiers réellement utilisés", 2200);
  await hideNarration(page);

  await narrate(page, "La recherche des passages est calculée par pgvector (distance cosinus)", 2100);
  await hideNarration(page);
  await askQuestion(page, "Comment la recherche par similarité est-elle calculée ?", 6);

  await narrate(page, "Des réponses fondées sur le dépôt, sources à l'appui. ✨", 2600);
  await page.waitForTimeout(beat(1200));
});
