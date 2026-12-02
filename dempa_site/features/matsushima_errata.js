(() => {
  const form = document.querySelector("#page-lookup");
  const input = document.querySelector("#printed-page");
  const message = document.querySelector("#lookup-message");
  const pages = new Map([...document.querySelectorAll("a[data-page]")].map(link => [link.dataset.page, link.href]));

  function lookUp(replace) {
    const match = input.value.normalize("NFKC").trim().match(/^(?:p\.?\s*)?(\d+)\s*(?:頁|ページ)?$/i);
    const page = match ? String(Number(match[1])) : "";
    const href = pages.get(page);
    if (href) {
      if (replace) location.replace(href);
      else location.assign(href);
    } else {
      message.textContent = page ? "原本" + page + "頁に登録された項目はありません。" : "印刷頁を数字で入力してください。";
      input.focus();
    }
  }

  form.addEventListener("submit", event => { event.preventDefault(); lookUp(false); });
  const page = new URLSearchParams(location.search).get("page");
  if (page) { input.value = page; lookUp(true); }
})();
