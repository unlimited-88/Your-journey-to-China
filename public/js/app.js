(function () {
  const intro = document.getElementById("intro");
  window.enterSite = function () {
    if (!intro) return;
    intro.classList.add("hidden");
    const video = document.getElementById("introVideo");
    if (video) {
      video.muted = false;
      video.volume = 0.6;
      video.play().catch(() => {});
    }
    sessionStorage.setItem("travelt_intro_seen", "yes");
  };
  if (intro) {
    if (sessionStorage.getItem("travelt_intro_seen") === "yes") intro.classList.add("hidden");
  }
  ["pointerdown", "keydown"].forEach((name) => {
    document.addEventListener(name, () => {
      const video = document.getElementById("introVideo");
      if (video) {
        video.muted = false;
        video.volume = 0.6;
        video.play().catch(() => {});
      }
    }, { once: true });
  });

  async function getCsrf() {
    const response = await fetch("/api/csrf");
    const data = await response.json();
    return data.csrf;
  }

  document.querySelectorAll("[data-request-form]").forEach(async (form) => {
    const csrf = await getCsrf();
    form.querySelector("[name=csrf]").value = csrf;
  });

  document.querySelectorAll("[data-login-form]").forEach(async (form) => {
    const csrf = await getCsrf();
    form.querySelector("[name=csrf]").value = csrf;
  });

  const requestForm = document.querySelector("[data-request-form]");
  if (requestForm) {
    requestForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const error = document.querySelector(".form-error");
      const formData = new FormData(requestForm);
      const body = Object.fromEntries(formData.entries());
      const response = await fetch("/api/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      const data = await response.json();
      if (!response.ok) {
        error.textContent = data.error || "تعذر إرسال الطلب.";
        error.style.display = "block";
        return;
      }
      document.body.innerHTML = `<main class="login-card"><div class="mini">تم الاستلام</div><h1>شكراً لك</h1><p>تم استلام طلبك برقم ${data.id}.</p><a class="btn" href="/">العودة للرئيسية</a></main>`;
    });
  }

  document.querySelectorAll(".status-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const id = form.dataset.id;
      const body = Object.fromEntries(new FormData(form).entries());
      const response = await fetch(`/api/admin/status/${id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      if (response.ok) location.reload();
    });
  });
})();
