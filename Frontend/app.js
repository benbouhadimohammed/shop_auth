const authView = document.querySelector("#auth-view");
const dashboardView = document.querySelector("#dashboard-view");
const loginForm = document.querySelector("#login-form");
const totpForm = document.querySelector("#totp-form");
const registerForm = document.querySelector("#register-form");
const authMessage = document.querySelector("#auth-message");
const dashboardMessage = document.querySelector("#dashboard-message");

let pendingToken = "";
let accessToken = "";
let monthlyData = [];

const money = (amount) =>
  new Intl.NumberFormat("fr-DZ", {
    style: "currency",
    currency: "DZD",
    maximumFractionDigits: 0,
  }).format(Number(amount) || 0);

const number = (value) => new Intl.NumberFormat("fr-DZ").format(Number(value) || 0);

async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...options.headers,
    },
  });
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error("Le serveur a retourné une réponse illisible.");
  }
  if (!response.ok) {
    if (response.status === 401 && accessToken) {
      signOut("Votre session a expiré. Veuillez vous reconnecter.");
    }
    // Erreur de validation : FastAPI renvoie une liste au lieu d'un texte
    const detail = Array.isArray(body.detail) ? body.detail.map((item) => item.msg).join(" ") : body.detail;
    throw new Error(detail || body.message || body.error || "Une erreur est survenue. Réessayez.");
  }
  return body;
}

function showAuthMessage(message, type = "error") {
  authMessage.textContent = message;
  authMessage.className = `notice ${type}`;
}

function showDashboardMessage(message, type = "error") {
  dashboardMessage.textContent = message;
  dashboardMessage.className = `notice ${type}`;
}

function setBusy(form, busy, label) {
  const button = form.querySelector('button[type="submit"]');
  if (!button.dataset.label) button.dataset.label = button.firstElementChild.textContent;
  button.disabled = busy;
  button.firstElementChild.textContent = busy ? label : button.dataset.label;
}

const authSteps = {
  login: [loginForm, "ESPACE ANALYSTE", "Bon retour parmi nous", "Connectez-vous pour accéder à votre tableau de bord."],
  register: [registerForm, "NOUVEAU COMPTE", "Créer un compte", "Vous activerez ensuite la vérification en deux étapes."],
  totp: [totpForm, "VÉRIFICATION EN DEUX ÉTAPES", "Vérifiez votre identité", "Une dernière étape pour accéder à votre espace."],
  setup: [totpForm, "VÉRIFICATION EN DEUX ÉTAPES", "Protégez votre compte", "À faire une seule fois, avec votre téléphone."],
};

function showStep(name) {
  const [form, label, title, subtitle] = authSteps[name];
  for (const item of [loginForm, registerForm, totpForm]) item.classList.toggle("hidden", item !== form);
  document.querySelector("#auth-step-label").textContent = label;
  document.querySelector("#auth-title").textContent = title;
  document.querySelector("#auth-subtitle").textContent = subtitle;
  authMessage.classList.add("hidden");
}

function showTotpStep(result) {
  if (!result.pre_auth_token || !result.mfa_required) {
    throw new Error("La réponse du serveur ne contient pas le jeton de vérification attendu.");
  }
  pendingToken = result.pre_auth_token;
  setQrCode(result.qr_code, result.totp_secret);
  showStep(result.qr_code ? "setup" : "totp");
  document.querySelector("#totp-code").focus();
}

function setQrCode(image = "", secret = "") {
  document.querySelector("#totp-setup").classList.toggle("hidden", !image);
  const qr = document.querySelector("#totp-qr");
  if (image) qr.src = image;
  else qr.removeAttribute("src");
  document.querySelector("#totp-secret").textContent = secret;
}

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authMessage.classList.add("hidden");
  const form = new FormData(registerForm);
  if (form.get("password") !== form.get("confirm")) {
    showAuthMessage("Les deux mots de passe sont différents.");
    return;
  }
  setBusy(registerForm, true, "Création…");
  try {
    const result = await request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
    });
    document.querySelector("#email").value = form.get("email");
    registerForm.reset();
    showTotpStep(result);
  } catch (error) {
    showAuthMessage(error.message);
  } finally {
    setBusy(registerForm, false, "Création…");
  }
});

document.querySelector("#show-register").addEventListener("click", () => showStep("register"));

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authMessage.classList.add("hidden");
  setBusy(loginForm, true, "Vérification…");
  const form = new FormData(loginForm);
  try {
    const result = await request("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: form.get("email"),
        password: form.get("password"),
      }),
    });
    showTotpStep(result);
  } catch (error) {
    showAuthMessage(error.message);
  } finally {
    setBusy(loginForm, false, "Vérification…");
  }
});

totpForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authMessage.classList.add("hidden");
  setBusy(totpForm, true, "Vérification…");
  try {
    const code = new FormData(totpForm).get("code");
    const result = await request("/auth/2fa/verify", {
      method: "POST",
      body: JSON.stringify({ pre_auth_token: pendingToken, code }),
    });
    if (!result.access_token) throw new Error("Le serveur n’a pas retourné de jeton d’accès.");
    accessToken = result.access_token;
    pendingToken = "";
    setQrCode();
    const email = document.querySelector("#email").value.trim();
    const displayName = email.split("@")[0] || "Analyste";
    document.querySelector("#user-name").textContent = displayName;
    document.querySelector("#user-avatar").textContent = displayName.charAt(0).toUpperCase();
    document.querySelector("#top-avatar").textContent = displayName.charAt(0).toUpperCase();
    authView.classList.add("hidden");
    dashboardView.classList.remove("hidden");
    document.querySelector("#today-date").textContent = new Intl.DateTimeFormat("fr-DZ", {
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(new Date());
    await loadDashboard();
  } catch (error) {
    showAuthMessage(error.message);
  } finally {
    setBusy(totpForm, false, "Vérification…");
  }
});

for (const button of document.querySelectorAll("[data-back-to-login]")) {
  button.addEventListener("click", () => {
    pendingToken = "";
    totpForm.reset();
    setQrCode();
    showStep("login");
  });
}

document.querySelector("#password-toggle").addEventListener("click", (event) => {
  const password = document.querySelector("#password");
  const visible = password.type === "password";
  password.type = visible ? "text" : "password";
  event.currentTarget.textContent = visible ? "Masquer" : "Afficher";
});

function signOut(message = "") {
  accessToken = "";
  pendingToken = "";
  dashboardView.classList.add("hidden");
  authView.classList.remove("hidden");
  totpForm.reset();
  loginForm.reset();
  setQrCode();
  showStep("login");
  dashboardMessage.classList.add("hidden");
  if (message) showAuthMessage(message);
}

document.querySelector("#logout-button").addEventListener("click", () => signOut());
document.querySelector("#refresh-button").addEventListener("click", loadDashboard);
document.querySelector("#menu-button").addEventListener("click", () => {
  document.querySelector("#sidebar").classList.toggle("open");
});

async function loadDashboard() {
  dashboardMessage.classList.add("hidden");
  const refresh = document.querySelector("#refresh-button");
  refresh.classList.add("spinning");
  try {
    const [summary, monthly, products, wilayas, orders] = await Promise.all([
      request("/api/sales/summary"),
      request("/api/sales/monthly"),
      request("/api/sales/top-products"),
      request("/api/sales/by-wilaya"),
      request("/api/sales/recent-orders"),
    ]);
    document.querySelector("#stat-revenue").textContent = money(summary.revenue);
    document.querySelector("#stat-orders").textContent = number(summary.order_count);
    document.querySelector("#stat-average").textContent = money(summary.average_order);
    document.querySelector("#stat-customers").textContent = number(summary.customer_count);
    monthlyData = monthly;
    document.querySelector("#chart-total").textContent = money(
      monthly.reduce((total, item) => total + Number(item.revenue || 0), 0),
    );
    renderMonthlyChart(monthly);
    renderProducts(products);
    renderWilayas(wilayas);
    renderOrders(orders);
  } catch (error) {
    showDashboardMessage(error.message);
  } finally {
    refresh.classList.remove("spinning");
  }
}

function renderMonthlyChart(rows) {
  const canvas = document.querySelector("#monthly-chart");
  const context = canvas.getContext("2d");
  const bounds = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.floor(bounds.width * ratio));
  canvas.height = Math.max(1, Math.floor(bounds.height * ratio));
  context.scale(ratio, ratio);
  const width = bounds.width;
  const height = bounds.height;
  const padding = { top: 12, right: 7, bottom: 28, left: 47 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const monthFormat = new Intl.DateTimeFormat("fr-DZ", { month: "short" });
  const values = rows.map((row) => Number(row.revenue) || 0);
  const max = Math.max(...values, 1);
  const count = Math.max(rows.length, 1);
  const slot = plotWidth / count;
  const barWidth = Math.min(24, slot * 0.56);

  context.clearRect(0, 0, width, height);
  context.font = '9px "DM Sans", sans-serif';
  context.textBaseline = "middle";
  for (let tick = 0; tick <= 3; tick += 1) {
    const y = padding.top + plotHeight - (plotHeight * tick) / 3;
    context.strokeStyle = "#edf0f4";
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(padding.left, y);
    context.lineTo(width - padding.right, y);
    context.stroke();
    context.fillStyle = "#a0a9b5";
    context.textAlign = "right";
    context.fillText(shortMoney((max * tick) / 3), padding.left - 7, y);
  }

  rows.forEach((row, index) => {
    const value = Number(row.revenue) || 0;
    const barHeight = (value / max) * plotHeight;
    const x = padding.left + index * slot + (slot - barWidth) / 2;
    const y = padding.top + plotHeight - barHeight;
    context.fillStyle = index === rows.length - 1 ? "#159b78" : "#b8e7d8";
    roundedRect(context, x, y, barWidth, Math.max(2, barHeight), 4);
    context.fill();
    const [year, month] = row.month.split("-").map(Number);
    const label = monthFormat.format(new Date(year, month - 1, 1)).replace(".", "");
    context.fillStyle = "#909bab";
    context.textAlign = "center";
    context.fillText(label, x + barWidth / 2, height - 11);
  });
}

function shortMoney(value) {
  const amount = Number(value) || 0;
  if (amount >= 1_000_000) return `${(amount / 1_000_000).toFixed(1)}M`;
  if (amount >= 1_000) return `${(amount / 1_000).toFixed(0)}k`;
  return String(Math.round(amount));
}

function roundedRect(context, x, y, width, height, radius) {
  const r = Math.min(radius, width / 2, height / 2);
  context.beginPath();
  context.moveTo(x + r, y);
  context.arcTo(x + width, y, x + width, y + height, r);
  context.arcTo(x + width, y + height, x, y + height, r);
  context.arcTo(x, y + height, x, y, r);
  context.arcTo(x, y, x + width, y, r);
  context.closePath();
}

function renderProducts(products) {
  const container = document.querySelector("#products-list");
  if (!products.length) {
    container.innerHTML = '<div class="empty-state">Aucune vente confirmée pour le moment.</div>';
    return;
  }
  container.innerHTML = products.map((product, index) => `
    <div class="product-row">
      <span class="product-rank">${String(index + 1).padStart(2, "0")}</span>
      <div class="product-info"><strong>${escapeHtml(product.name)}</strong><small>${number(product.quantity)} articles vendus</small></div>
      <span class="product-value">${money(product.revenue)}</span>
    </div>`).join("");
}

function renderWilayas(wilayas) {
  const container = document.querySelector("#wilaya-list");
  if (!wilayas.length) {
    container.innerHTML = '<div class="empty-state">Aucune donnée géographique disponible.</div>';
    return;
  }
  const max = Math.max(...wilayas.map((item) => Number(item.revenue) || 0), 1);
  container.innerHTML = wilayas.map((item) => {
    const width = Math.max(2, ((Number(item.revenue) || 0) / max) * 100);
    return `<div class="wilaya-row">
      <span class="wilaya-name">${escapeHtml(item.wilaya)}</span>
      <span class="progress-track"><span class="progress-fill" style="width:${width}%"></span></span>
      <span class="wilaya-value">${money(item.revenue)}</span>
    </div>`;
  }).join("");
}

function renderOrders(orders) {
  const container = document.querySelector("#orders-body");
  if (!orders.length) {
    container.innerHTML = '<tr><td colspan="3" class="empty-state">Aucune commande récente.</td></tr>';
    return;
  }
  const statuses = {
    delivered: ["Livrée", "status-delivered"],
    paid: ["Payée", "status-paid"],
    pending: ["En attente", "status-pending"],
    cancelled: ["Annulée", "status-cancelled"],
  };
  container.innerHTML = orders.map((order) => {
    const [label, className] = statuses[order.status] || [order.status, "status-pending"];
    return `<tr>
      <td class="customer-cell" title="${escapeHtml(order.customer)}">${escapeHtml(order.customer)}</td>
      <td><span class="status-badge ${className}">${label}</span></td>
      <td>${money(order.total)}</td>
    </tr>`;
  }).join("");
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

let resizeTimer;
window.addEventListener("resize", () => {
  window.clearTimeout(resizeTimer);
  resizeTimer = window.setTimeout(() => {
    if (!dashboardView.classList.contains("hidden")) {
      renderMonthlyChart(monthlyData);
    }
  }, 120);
});
