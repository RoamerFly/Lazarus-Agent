/* Local validation stage: show build information without release checks. */
(() => {
  const button = document.getElementById("aboutButton");
  const dialog = document.getElementById("aboutDialog");
  if (!button || !dialog) return;

  dialog.innerHTML = `
    <form method="dialog" class="about-card">
      <button class="about-close" aria-label="关闭" value="close">×</button>
      <h2>关于</h2>
      <p id="aboutVersion">正在读取本地版本…</p>
      <p class="about-copy">遗留 Android 软件复活智能体。修复结果仍需在目标设备上复测。</p>
      <p class="about-status" role="status">本地验证阶段暂无发布包。</p>
      <p class="about-links"><a id="projectLink" href="#">项目主页</a> <a id="issuesLink" href="#">提交问题</a></p>
    </form>`;

  const version = dialog.querySelector("#aboutVersion");
  const openExternal = (link, url) => {
    link.onclick = (event) => {
      event.preventDefault();
      window.open(url, "_blank", "noopener,noreferrer");
    };
  };
  button.addEventListener("click", async () => {
    if (!dialog.open) dialog.showModal();
    try {
      const response = await fetch("/api/updates/about");
      const info = await response.json();
      if (!response.ok) throw new Error("无法读取本地版本信息。");
      version.textContent = `当前版本 v${info.version} · ${info.platform}`;
      openExternal(dialog.querySelector("#projectLink"), info.repository_url);
      openExternal(dialog.querySelector("#issuesLink"), info.issues_url);
    } catch (_error) {
      version.textContent = "本地版本信息暂不可用";
    }
  });
})();
