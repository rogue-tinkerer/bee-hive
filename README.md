# Grad School & Fellowship Pipeline

An automated, zero-cost system that scours the internet daily for Post-BSc **MSc, Direct-PhD, and Research Fellowship** opportunities, paired with an interactive web dashboard for Kanban tracking, dynamic document checklists, a reusable Master Document Vault, and a Professor Cold-Email CRM.

## 5-Minute Setup on GitHub (Free)

1. **Create a GitHub Repository**
   - Go to [github.com/new](https://github.com/new) and create a new **Public** repository (e.g., `grad-fellowship-pipeline`).
2. **Upload All Files**
   - Extract this `.zip` archive and upload all files/folders (including the `.github` folder) into the repository root.
3. **Enable GitHub Pages (Your Live Dashboard)**
   - In your repo, go to **Settings → Pages**.
   - Under **Build and deployment**, set Source to **Deploy from a branch**, select `main` and `/ (root)`, then click **Save**.
   - Within ~1 minute, your dashboard will be live at `https://<your-username>.github.io/grad-fellowship-pipeline/`.
   - Pin that link to your phone's home screen so it behaves like a native app.
4. **Enable Daily Auto-Scouring (GitHub Actions)**
   - Go to **Settings → Actions → General → Workflow permissions**, select **Read and write permissions**, and click **Save**.
   - Go to the **Actions** tab, select **Daily Grad School & Fellowship Scour**, and click **Run workflow** to test your first live scour immediately.
5. **(Optional) Enable Telegram or Discord Alerts**
   - Go to **Settings → Secrets and variables → Actions → New repository secret**.
   - For Telegram: add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
   - For Discord: add `DISCORD_WEBHOOK_URL`.

## Customizing Sources & Keywords
Edit `config.yaml` directly on GitHub to add new university portals, RSS feeds, or field keywords. Every daily run merges new finds into `data/opportunities.json` without touching your personal progress or notes.

## Syncing Personal Progress Between PC & Phone
Your Kanban stages, checked documents, LOR statuses, and Professor CRM are stored privately in your browser's `localStorage`. Use the **Export Backup** / **Import Backup** buttons in the top bar whenever you want to sync between devices.
"# bee-hive" 
