/* ZYN storefront - static build (no server needed) */
(function () {
  const D = window.ZYN_DATA;
  const P = D.products;
  const CART_KEY = 'zyn_cart_v1';

  /* ---------- helpers ---------- */
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (v) => Number(String(v == null ? 0 : v).replace(/,/g, '')) || 0;
  const money = (v) => 'LE ' + num(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const coll = (h) => D.collections.find((c) => c.handle === h);
  const href = (p) => '#' + p;

  const icon = {
    search: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/></svg>',
    account: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="10" r="3.2"/><path d="M5.8 18.5c1.5-3 4-4 6.2-4s4.7 1 6.2 4"/></svg>',
    cart: '<svg viewBox="0 0 24 24"><path d="M4 7h16l-1.4 12.2a2 2 0 0 1-2 1.8H7.4a2 2 0 0 1-2-1.8L4 7Z"/><path d="M8.5 7a3.5 3.5 0 0 1 7 0"/></svg>',
    spark: '<svg viewBox="0 0 24 24"><path d="M12 3v18M3 12h18M6.3 6.3l11.4 11.4M17.7 6.3 6.3 17.7"/></svg>',
    up: '<svg viewBox="0 0 24 24"><path d="m6 14 6-6 6 6"/></svg>',
    close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    check: '<svg viewBox="0 0 24 24"><path d="m4 12.5 5 5L20 6.5"/></svg>',
    box: '<svg viewBox="0 0 24 24"><path d="M12 3 3.5 7.2v9.6L12 21l8.5-4.2V7.2L12 3Z"/><path d="M3.5 7.2 12 11.4l8.5-4.2M12 11.4V21"/></svg>',
    sliders: '<svg viewBox="0 0 24 24"><path d="M7 3v18M7 8H4M7 8h3M17 3v18M17 15h-3M17 15h3"/><circle cx="7" cy="8" r="1.6"/><circle cx="17" cy="15" r="1.6"/></svg>',
    chat: '<svg viewBox="0 0 24 24"><path d="M20 12.5c0 3.6-3.6 6.5-8 6.5-1 0-2-.2-2.9-.5L4 21l1.4-3.6C4.5 16.1 4 14.4 4 12.5 4 8.9 7.6 6 12 6s8 2.9 8 6.5Z"/></svg>',
    refresh: '<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 0 1 13.7-5.6L20 8"/><path d="M20 4v4.5h-4.5"/><path d="M20 12a8 8 0 0 1-13.7 5.6L4 16"/><path d="M4 20v-4.5h4.5"/></svg>',
    lock: '<svg viewBox="0 0 24 24"><rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/></svg>',
    leaf: '<svg viewBox="0 0 24 24"><path d="M5 19c0-8 5-13 14-13 0 9-5 14-14 13Z"/><path d="M5 19c3-5 6-7 10-8"/></svg>',
    left: '<svg viewBox="0 0 24 24"><path d="m14 6-6 6 6 6"/></svg>',
    right: '<svg viewBox="0 0 24 24"><path d="m10 6 6 6-6 6"/></svg>',
    down: '<svg viewBox="0 0 24 24"><path d="m6 10 6 6 6-6"/></svg>',
    star: '<svg viewBox="0 0 24 24"><path d="m12 3.5 2.7 5.6 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 10l6.1-.9L12 3.5Z"/></svg>',
    fb: '<svg viewBox="0 0 24 24"><path d="M13.5 21v-8h2.7l.4-3.1h-3.1V7.9c0-.9.3-1.5 1.6-1.5h1.6V3.6c-.3 0-1.3-.1-2.4-.1-2.4 0-4 1.5-4 4.1v2.3H7.6V13h2.7v8h3.2Z"/></svg>',
    ig: '<svg viewBox="0 0 24 24"><path d="M12 2.2c-2.7 0-3 0-4.1.1-1 0-1.8.2-2.4.5-.7.2-1.2.6-1.8 1.1-.5.6-.9 1.1-1.1 1.8-.3.6-.4 1.4-.5 2.4C2 9.2 2 9.5 2 12s0 2.8.1 3.9c0 1 .2 1.8.5 2.4.2.7.6 1.2 1.1 1.8.6.5 1.1.9 1.8 1.1.6.3 1.4.4 2.4.5 1.1.1 1.4.1 4.1.1s3 0 4.1-.1c1 0 1.8-.2 2.4-.5.7-.2 1.2-.6 1.8-1.1.5-.6.9-1.1 1.1-1.8.3-.6.4-1.4.5-2.4.1-1.1.1-1.4.1-3.9s0-2.8-.1-3.9c0-1-.2-1.8-.5-2.4-.2-.7-.6-1.2-1.1-1.8-.6-.5-1.1-.9-1.8-1.1-.6-.3-1.4-.4-2.4-.5C15 2.2 14.7 2.2 12 2.2Zm0 1.8c2.7 0 3 0 4 .1.9 0 1.4.2 1.7.3.4.2.7.4 1 .7.3.3.5.6.7 1 .1.3.3.8.3 1.7.1 1 .1 1.3.1 4s0 3-.1 4c0 .9-.2 1.4-.3 1.7-.2.4-.4.7-.7 1-.3.3-.6.5-1 .7-.3.1-.8.3-1.7.3-1 .1-1.3.1-4 .1s-3 0-4-.1c-.9 0-1.4-.2-1.7-.3-.4-.2-.7-.4-1-.7-.3-.3-.5-.6-.7-1-.1-.3-.3-.8-.3-1.7-.1-1-.1-1.3-.1-4s0-3 .1-4c0-.9.2-1.4.3-1.7.2-.4.4-.7.7-1 .3-.3.6-.5 1-.7.3-.1.8-.3 1.7-.3 1-.1 1.3-.1 4-.1Zm0 3.1a4.9 4.9 0 1 0 0 9.8 4.9 4.9 0 0 0 0-9.8Zm0 8.1a3.2 3.2 0 1 1 0-6.4 3.2 3.2 0 0 1 0 6.4Zm6.3-8.3a1.2 1.2 0 1 1-2.4 0 1.2 1.2 0 0 1 2.4 0Z"/></svg>'
  };

  /* ---------- cart ---------- */
  let cart = [];
  try { cart = JSON.parse(localStorage.getItem(CART_KEY) || '[]'); } catch (e) { cart = []; }
  const saveCart = () => { try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch (e) {} paintCount(); };
  const cartCount = () => cart.reduce((n, i) => n + i.qty, 0);
  const cartTotal = () => cart.reduce((n, i) => n + i.qty * Number(i.price), 0);
  function paintCount() {
    const n = cartCount();
    const el = $('#cartCount');
    if (el) { el.textContent = n; el.style.display = n ? 'block' : 'none'; }
  }
  function addToCart(handle, variant, qty) {
    const key = handle + '|' + variant;
    const found = cart.find((i) => i.handle + '|' + i.variant === key);
    const price = variantPrice(handle, variant);
    if (found) found.qty += qty;
    else cart.push({ handle, variant, qty, price });
    saveCart();
    renderDrawer();
    openDrawer();
  }
  function variantPrice(handle, variantTitle) {
    const p = P[handle];
    const v = p.variants.find((x) => x.title === variantTitle) || p.variants[0];
    return v.price;
  }

  /* ---------- drawer ---------- */
  function openDrawer() { $('#overlay').classList.add('open'); $('#drawer').classList.add('open'); document.body.style.overflow = 'hidden'; }
  function closeDrawer() { $('#overlay').classList.remove('open'); $('#drawer').classList.remove('open'); document.body.style.overflow = ''; }
  function renderDrawer() {
    const body = $('#drawerBody'), foot = $('#drawerFoot');
    if (!cart.length) {
      body.innerHTML = '<div class="drawer-empty"><p>Your cart is empty</p><a class="btn" href="#/collections/bottoms" data-close-drawer>Continue shopping</a></div>';
      foot.innerHTML = '';
      return;
    }
    body.innerHTML = cart.map((i, n) => {
      const p = P[i.handle];
      return `<div class="cart-item">
        <img src="${esc(p.images[0])}" alt="${esc(p.title)}">
        <div>
          <p class="name">${esc(p.title)}</p>
          <div class="variant">${esc(i.variant)}</div>
          <div class="qty">
            <button data-qty="${n}" data-d="-1" aria-label="Decrease">&minus;</button>
            <span>${i.qty}</span>
            <button data-qty="${n}" data-d="1" aria-label="Increase">+</button>
          </div>
          <div><button class="remove" data-remove="${n}">Remove</button></div>
        </div>
        <div class="price">${money(i.qty * Number(i.price))}</div>
      </div>`;
    }).join('');
    foot.innerHTML = `<div class="subtotal"><span>Subtotal</span><span>${money(cartTotal())}</span></div>
      <p class="drawer-note">Taxes, discounts and shipping calculated at checkout</p>
      <a class="btn block" href="#/checkout" data-close-drawer>Check out</a>`;
    $$('[data-qty]', body).forEach((b) => b.addEventListener('click', () => {
      const n = +b.dataset.qty, d = +b.dataset.d;
      cart[n].qty += d;
      if (cart[n].qty < 1) cart.splice(n, 1);
      saveCart(); renderDrawer();
    }));
    $$('[data-remove]', body).forEach((b) => b.addEventListener('click', () => {
      cart.splice(+b.dataset.remove, 1); saveCart(); renderDrawer();
    }));
  }

  /* ---------- shared bits ---------- */
  const savePill = (p) => p.save ? `<span class="save-pill">${icon.spark}Save ${p.save}%</span>` : '';
  const priceLine = (p) => `<div class="price-line">${p.compare ? `<span class="was">${money(p.compare)}</span>` : ''}<span class="now">${money(p.price)}</span></div>`;

  function productCard(handle, withVendor) {
    const p = P[handle];
    return `<a class="product-card" href="${href('/products/' + p.handle)}">
      <div class="thumb"><img src="${esc(p.images[0])}" alt="${esc(p.title)}" loading="lazy">${savePill(p)}</div>
      <h4>${esc(p.title)}</h4>
      ${withVendor ? '<p class="vendor">Vendor: ZYN</p>' : ''}
      ${priceLine(p)}
    </a>`;
  }

  function trustBadges() {
    const items = [['box', 'Fast Shipping'], ['sliders', 'Affordable Prices'], ['chat', 'Excellent Customer Service'], ['star', 'Top Quality']];
    return `<div class="wrap"><div class="trust">${items.map(([i, t]) => `<div class="item">${icon[i]}<span>${t}</span></div>`).join('')}</div></div>`;
  }

  /* ---------- views ---------- */
  function viewHome() {
    const best = (h) => coll(h).products.map((x) => productCard(x)).join('');
    return `
    <section class="hero">
      <picture>
        <source media="(max-width:720px)" srcset="assets/asset-2.png">
        <img class="hero-desktop" src="assets/asset-1.png" alt="ZYN - Designed to move with you">
      </picture>
    </section>

    <section class="section wrap">
      <h2 class="section-title">Check Our Collections</h2>
      <div class="collection-grid">
        ${['bundles', 'bottoms', 'tops'].map((h) => {
          const c = coll(h);
          return `<a class="collection-card" href="${href('/collections/' + c.handle)}">
            <div class="thumb"><img src="${esc(c.image)}" alt="${esc(c.title)}" loading="lazy"></div>
            <h3>${esc(c.title)}</h3>
          </a>`;
        }).join('')}
      </div>
    </section>

    <section class="section wrap">
      <h2 class="section-title center">Our Best Sellers</h2>
      <div class="tabs" id="homeTabs">
        <button class="active" data-tab="bottoms">Bottoms</button>
        <button data-tab="tops">Tops</button>
      </div>
      <div class="card-row row-scroller" id="homeRow">${best('bottoms')}</div>
      <div class="center-actions">
        <button class="round-btn" id="toTop" aria-label="Back to top">${icon.up}</button>
        <a class="btn" href="${href('/collections/bottoms')}" id="viewAll">View all</a>
      </div>
    </section>

    <section class="wrap">
      <div class="trending">
        <div class="shot"><img src="assets/asset-11.jpg" alt="ZYN outfit" loading="lazy"></div>
        <div class="shot"><img src="assets/asset-12.jpg" alt="ZYN outfit" loading="lazy"></div>
        <div class="copy">
          <h2>Our Trending Pieces</h2>
          <a class="btn" href="${href('/collections/bottoms')}">Shop All Collections</a>
        </div>
      </div>
    </section>

    ${trustBadges()}`;
  }

  function viewCollection(handle) {
    const c = coll(handle);
    if (!c) return viewNotFound();
    const items = c.products.slice();
    const card = (h) => {
      const p = P[h];
      return `<div class="ccard">
        <a class="product-card" href="${href('/products/' + p.handle)}">
          <div class="thumb"><img src="${esc(p.images[0])}" alt="${esc(p.title)}" loading="lazy">${savePill(p)}</div>
        </a>
        <p class="vendor">ZYN</p>
        <a href="${href('/products/' + p.handle)}"><h4>${esc(p.title)}</h4></a>
        ${priceLine(p)}
        <a class="btn block choose-btn" href="${href('/products/' + p.handle)}">Choose options</a>
      </div>`;
    };
    return `
    <div class="wrap">
      <div class="crumbs"><a href="#/">Home</a><span>/</span><span>${esc(c.title)}</span></div>
      <h1 class="page-title">${esc(c.title)}</h1>
      <div class="collection-bar">
        <button class="filter-btn" id="filterToggle">
          <svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>
          Filter
        </button>
        <div class="bar-right">
          <label class="sortlab">Sort by:
            <select id="sortBy">
              <option value="featured">Best selling</option>
              <option value="az">Alphabetically, A-Z</option>
              <option value="za">Alphabetically, Z-A</option>
              <option value="low">Price, low to high</option>
              <option value="high">Price, high to low</option>
            </select>
          </label>
          <span class="count" id="prodCount">${items.length} product${items.length === 1 ? '' : 's'}</span>
        </div>
      </div>
      <div class="filters" id="filters">
        <fieldset>
          <legend>Availability</legend>
          <label><input type="checkbox" checked> In stock (${items.length})</label>
        </fieldset>
        <fieldset>
          <legend>Price</legend>
          <label>From <input type="number" placeholder="0" style="width:80px;margin-left:6px;padding:6px 8px;border:1px solid var(--line);border-radius:4px"></label>
          <label>To <input type="number" placeholder="1000" style="width:80px;margin-left:6px;padding:6px 8px;border:1px solid var(--line);border-radius:4px"></label>
        </fieldset>
      </div>
      <div class="grid-4" id="collectionGrid">${items.map(card).join('')}</div>
    </div>`;
  }

  function viewProduct(handle) {
    const p = P[handle];
    if (!p) return viewNotFound();
    const imgs = p.images;
    const opt1 = p.optionValues[0] || [];
    const opt2 = p.optionValues[1] || null;
    const viewers = 8 + Math.floor(Math.random() * 11);
    return `
    <div class="wrap">
      <div class="product-layout">
        <div class="gallery">
          ${imgs.map((s, i) => `<img src="${esc(s)}" alt="${esc(p.title)} image ${i + 1}" ${i ? 'loading="lazy"' : ''}>`).join('')}
        </div>
        <div class="pdp-col">
          <div class="pdp-card">
            <div class="crumbs"><a href="#/">Home</a><span>/</span><span>${esc(p.title)}</span></div>
            <div class="rating-line"><span class="stars">★★★★★</span><span class="rev">${esc(p.rating || '4.8')} - ${esc(p.reviews || '1356')} Reviews</span></div>
            <div class="viewer-note"><span class="pink-dot"></span>${viewers} PEOPLE ARE LOOKING AT THIS!</div>
            <ul class="perk-list">
              <li>${icon.refresh}100% Satisfaction Guaranteed</li>
              <li>${icon.chat}24/7 Customer Support</li>
              <li>${icon.lock}Trusted by Thousands</li>
              <li>${icon.leaf}Eco-Friendly Packaging</li>
            </ul>
            <h1 class="p-title">${esc(p.title)}</h1>
            <div class="p-price">
              ${p.compare ? `<span class="was">${money(p.compare)}</span>` : ''}
              <span class="now">${money(p.price)}</span>
              ${p.save ? `<span class="off">${icon.spark}SAVE ${p.save}%</span>` : ''}
            </div>
            ${p.desc ? `<div class="rte">${p.desc}</div>` : ''}
            <div class="opt">
              <div class="opt-label">${opt2 ? esc(p.options[0]) : 'Size'}: <span id="v1Label"></span></div>
              <div class="size-row" id="opt1">${opt1.map((v) => `<button class="size" data-v1="${esc(v)}">${esc(v)}</button>`).join('')}</div>
            </div>
            ${opt2 ? `<div class="opt"><div class="opt-label">${esc(p.options[1])}: <span id="v2Label"></span></div><div class="size-row" id="opt2">${opt2.map((v) => `<button class="size" data-v2="${esc(v)}">${esc(v)}</button>`).join('')}</div></div>` : ''}
            <div class="stock" id="stockLine" hidden><span class="green-dot"></span><span id="stockText"></span></div>
            <div class="stock-bar" id="stockBar" hidden><i></i></div>
            <div class="add-row"><button class="btn block" id="addBtn" disabled>Add to cart</button></div>
            <div class="review-card">
              <div class="review-nav">
                <button class="round-btn sm" id="revPrev" aria-label="Previous review">${icon.left}</button>
                <button class="round-btn sm" id="revNext" aria-label="Next review">${icon.right}</button>
              </div>
              <div id="reviewBody"></div>
            </div>
            <details class="policy-acc">
              <summary>${icon.box}<span>Shipping &amp; Return Policy</span>${icon.down}</summary>
              <div>
                <ul>
                  <li>Exchange available within 14 days of delivery</li>
                  <li>Refund available within 7 days of delivery</li>
                  <li>Item must be unused and in original condition</li>
                  <li>Refunds are processed after the item is inspected</li>
                </ul>
                <a href="${href('/policies/refund-policy')}">View full details</a>
              </div>
            </details>
          </div>
        </div>
      </div>
    </div>`;
  }

  function viewContact() {
    return `<div class="wrap"><div class="page-body">
      <h1>Contact</h1>
      <p>You can contact us through:</p>
      <p><strong>Via social media:</strong></p>
      <ul>
        <li><a href="${esc(D.site.instagram)}" target="_blank" rel="noopener">Instagram</a></li>
        <li><a href="${esc(D.site.facebook)}" target="_blank" rel="noopener">Facebook</a></li>
      </ul>
      <p><strong>Via email:</strong></p>
      <p><a href="mailto:${esc(D.site.email)}">${esc(D.site.email)}</a></p>
    </div></div>`;
  }

  function viewPolicy(which) {
    const pages = {
      'refund-policy': { t: 'Exchange &amp; Refund Policy', b: `
        <p>We want you to be happy with your purchase. ZYN accepts return and exchange requests within 7 days of receiving your order, subject to the following conditions:</p>
        <ul><li>Items must be unworn, unwashed, and in their original condition.</li>
        <li>All original tags and packaging must be intact.</li>
        <li>Items must be free from stains, odors, or damage caused after delivery.</li>
        <li>Proof of purchase or an order number is required.</li></ul>
        <h2>How to Request a Return or Exchange</h2>
        <p>Please contact our customer support team within 7 days of delivery and provide your order number and the reason for your request. Our team will review your request and provide the next steps.</p>
        <h2>Damaged or Incorrect Items</h2>
        <p>If you receive a damaged, defective, or incorrect item, please contact us as soon as possible with photos of the product so we can help resolve the issue.</p>
        <h2>Refunds</h2>
        <p>Once your returned item has been received and inspected, we will notify you of the refund status. Approved refunds will be processed through the applicable refund method.</p>
        <h2>Shipping Fees</h2>
        <p>Return or exchange shipping fees will be communicated before the return is arranged. Where the return is due to our error or a defective item, ZYN will cover the applicable return shipping costs.</p>
        <h2>Contact Us</h2>
        <p>For any return or exchange inquiries, please contact us at <a href="mailto:${esc(D.site.email)}">${esc(D.site.email)}</a>.</p>
        <p>Thank you for choosing ZYN Athleisure.</p>` },
      'privacy-policy': { t: 'Privacy Policy', b: `
        <p>This Privacy Policy describes how ZYN collects, uses and discloses your personal information when you visit or make a purchase from this store.</p>
        <h2>Personal Information We Collect</h2>
        <p>When you place an order we collect the details you give us: your name, phone number, delivery address, and order details. We also collect basic technical information about your device and browser.</p>
        <h2>How We Use Your Information</h2>
        <ul><li>To fulfil your order and arrange delivery.</li><li>To communicate with you about your order, returns and exchanges.</li><li>To improve the store and prevent fraud.</li></ul>
        <h2>Sharing</h2>
        <p>We share delivery details with the courier that carries your order. We do not sell your personal information.</p>
        <h2>Your Rights</h2>
        <p>You can ask us to access, correct or delete your personal information by contacting <a href="mailto:${esc(D.site.email)}">${esc(D.site.email)}</a>.</p>` },
      'shipping-returns-policy': { t: 'Shipping &amp; Returns Policy', b: `
        <h2>Shipping</h2>
        <p>Orders are prepared and handed to our courier as soon as possible after confirmation. Delivery time and shipping fees depend on your governorate and are confirmed with you before dispatch.</p>
        <h2>Returns and Exchanges</h2>
        <ul><li>Exchange available within 14 days of delivery</li><li>Refund available within 7 days of delivery</li><li>Item must be unused and in original condition</li><li>Refunds are processed after the item is inspected</li></ul>
        <p>To start a return or exchange, contact <a href="mailto:${esc(D.site.email)}">${esc(D.site.email)}</a> with your order number.</p>` }
    };
    const p = pages[which] || pages['refund-policy'];
    return `<div class="wrap"><div class="page-body"><h1>${p.t}</h1>${p.b}</div></div>`;
  }

  function viewCheckout() {
    if (!cart.length) {
      return `<div class="wrap"><div class="page-body"><h1>Your cart is empty</h1><p>Add a piece to your cart to check out.</p><p><a class="btn" href="#/collections/bottoms">Continue shopping</a></p></div></div>`;
    }
    return `<div class="wrap">
      <div class="crumbs"><a href="#/">Home</a><span>/</span><span>Checkout</span></div>
      <h1 class="page-title">Checkout</h1>
      <div class="checkout-layout">
        <form class="form-grid" id="orderForm">
          <div class="field"><label for="fname">Full name</label><input id="fname" name="name" required></div>
          <div class="field"><label for="fphone">Phone (WhatsApp)</label><input id="fphone" name="phone" required inputmode="tel"></div>
          <div class="field"><label for="fgov">Governorate</label><input id="fgov" name="gov" required></div>
          <div class="field"><label for="faddr">Address</label><textarea id="faddr" name="address" required></textarea></div>
          <div class="field"><label for="fnote">Notes (optional)</label><textarea id="fnote" name="notes"></textarea></div>
          <button class="btn block" type="submit">Send order</button>
          <p class="notice">Orders are sent to ZYN by email for confirmation and payment on delivery. Shipping is calculated with you before dispatch.</p>
        </form>
        <aside class="summary">
          <h3>Order summary</h3>
          ${cart.map((i) => `<div class="line"><span>${esc(P[i.handle].title)} (${esc(i.variant)}) × ${i.qty}</span><span>${money(i.qty * Number(i.price))}</span></div>`).join('')}
          <div class="total"><span>Subtotal</span><span>${money(cartTotal())}</span></div>
          <p class="drawer-note" style="margin-top:10px">Shipping calculated separately</p>
        </aside>
      </div>
    </div>`;
  }

  function viewNotFound() {
    return `<div class="wrap"><div class="page-body"><h1>Page not found</h1><p><a href="#/">Back to home</a></p></div></div>`;
  }

  /* ---------- router ---------- */
  function route() {
    const h = (location.hash || '#/').replace(/^#/, '');
    const parts = h.split('/').filter(Boolean);
    let html = '', after = null;
    if (!parts.length) { html = viewHome(); after = wireHome; }
    else if (parts[0] === 'collections' && parts[1]) { html = viewCollection(parts[1]); after = wireCollection; }
    else if (parts[0] === 'products' && parts[1]) { html = viewProduct(parts[1]); after = wireProduct; }
    else if (parts[0] === 'pages' && parts[1] === 'contact') { html = viewContact(); }
    else if (parts[0] === 'policies' && parts[1]) { html = viewPolicy(parts[1]); }
    else if (parts[0] === 'checkout') { html = viewCheckout(); after = wireCheckout; }
    else { html = viewNotFound(); }
    $('#app').innerHTML = html;
    window.scrollTo(0, 0);
    if (after) after();
  }

  function wireHome() {
    const row = $('#homeRow');
    $$('#homeTabs button').forEach((b) => b.addEventListener('click', () => {
      $$('#homeTabs button').forEach((x) => x.classList.remove('active'));
      b.classList.add('active');
      row.innerHTML = coll(b.dataset.tab).products.map((x) => productCard(x)).join('');
      const v = $('#viewAll');
      if (v) v.setAttribute('href', href('/collections/' + b.dataset.tab));
    }));
    const arrow = $('#toTop');
    if (arrow) arrow.addEventListener('click', () => {
      const r = $('#homeRow');
      r.scrollBy({ left: r.clientWidth * 0.8, behavior: 'smooth' });
    });
  }

  function wireCollection() {
    const grid = $('#collectionGrid');
    const handle = (location.hash.split('/')[2] || '').split('?')[0];
    const c = coll(handle);
    if (!c || !grid) return;
    const card = (h) => {
      const p = P[h];
      return `<div class="ccard">
        <a class="product-card" href="${href('/products/' + p.handle)}">
          <div class="thumb"><img src="${esc(p.images[0])}" alt="${esc(p.title)}" loading="lazy">${savePill(p)}</div>
        </a>
        <p class="vendor">ZYN</p>
        <a href="${href('/products/' + p.handle)}"><h4>${esc(p.title)}</h4></a>
        ${priceLine(p)}
        <a class="btn block choose-btn" href="${href('/products/' + p.handle)}">Choose options</a>
      </div>`;
    };
    $('#filterToggle').addEventListener('click', () => $('#filters').classList.toggle('open'));
    $('#sortBy').addEventListener('change', (e) => {
      let items = c.products.slice();
      const v = e.target.value;
      if (v === 'az') items.sort((a, b) => P[a].title.localeCompare(P[b].title));
      if (v === 'za') items.sort((a, b) => P[b].title.localeCompare(P[a].title));
      if (v === 'low') items.sort((a, b) => num(P[a].price) - num(P[b].price));
      if (v === 'high') items.sort((a, b) => num(P[b].price) - num(P[a].price));
      grid.innerHTML = items.map(card).join('');
    });
  }

  const REVIEWS = [
    { t: "I've tried so many high-end brands, but these are honestly on another level. The fabric feels like a second skin, so buttery soft but still holds everything in perfectly. I wore them for a heavy leg day and they didn't budge once!", w: 'Malak Mansour' },
    { t: "Finally, a pair of pants that actually stays up during downward dog! The high waistband is super flattering and doesn't roll down. Plus, they are 100% squat-proof, which is a must for me. So happy with this purchase.", w: 'Laila El-Sayed' },
    { t: "The attention to detail is impressive. The stitching is flat and doesn't irritate my skin, and the color is exactly like the pictures, super vibrant. It's rare to find this quality locally. I'm obsessed!", w: 'Farida' }
  ];

  function wireProduct() {
    const handle = (location.hash.split('/')[2] || '').split('?')[0];
    const p = P[handle];
    if (!p) return;
    const has2 = !!(p.optionValues[1] && p.optionValues[1].length);
    let v1 = null, v2 = has2 ? null : undefined;
    const stock = $('#stockLine'), stockText = $('#stockText'), stockBar = $('#stockBar'), add = $('#addBtn');
    const l1 = $('#v1Label'), l2 = $('#v2Label');

    function currentVariant() {
      if (!v1) return null;
      if (has2 && !v2) return null;
      const title = has2 ? v1 + ' / ' + v2 : v1;
      return p.variants.find((v) => v.title === title) || null;
    }
    function refresh() {
      if (l1) l1.textContent = v1 || '';
      if (l2) l2.textContent = v2 || '';
      const v = currentVariant();
      if (!v) {
        stock.hidden = false; stockBar.hidden = !p.stock;
        stockText.textContent = p.stock ? `CURRENTLY ${p.stock} ITEMS ARE IN STOCK!` : 'IN STOCK - READY TO SHIP';
        add.disabled = true; add.textContent = 'Add to cart'; return;
      }
      if (!v.available) {
        stock.hidden = false; stockBar.hidden = true;
        stockText.textContent = 'SOLD OUT IN THIS SIZE';
        add.disabled = true; add.textContent = 'Sold out'; return;
      }
      stock.hidden = false;
      stockText.textContent = p.stock ? `CURRENTLY ${p.stock} ITEMS ARE IN STOCK!` : 'IN STOCK - READY TO SHIP';
      stockBar.hidden = !p.stock;
      if (p.stock) {
        const pct = Math.max(8, Math.min(100, Math.round(Number(p.stock) / 60 * 100)));
        stockBar.querySelector('i').style.width = pct + '%';
      }
      add.disabled = false; add.textContent = 'Add to cart';
    }
    $$('#opt1 .size').forEach((b) => {
      const v = p.variants.find((x) => x.title === (has2 ? b.dataset.v1 + ' / ' + (p.optionValues[1][0] || '') : b.dataset.v1));
      if (v && !v.available) b.classList.add('sold');
      b.addEventListener('click', () => {
        $$('#opt1 .size').forEach((x) => x.classList.remove('active'));
        b.classList.add('active'); v1 = b.dataset.v1; refresh();
      });
    });
    if (has2) $$('#opt2 .size').forEach((b) => b.addEventListener('click', () => {
      $$('#opt2 .size').forEach((x) => x.classList.remove('active'));
      b.classList.add('active'); v2 = b.dataset.v2; refresh();
    }));
    add.addEventListener('click', () => {
      const v = currentVariant();
      if (!v || !v.available) return;
      addToCart(p.handle, v.title, 1);
    });

    // preselect the first available size combination, like the live store
    const firstOk = p.variants.find((v) => v.available) || p.variants[0];
    if (firstOk) {
      v1 = firstOk.o1;
      if (has2) v2 = firstOk.o2;
      $$('#opt1 .size').forEach((b) => b.classList.toggle('active', b.dataset.v1 === v1));
      if (has2) $$('#opt2 .size').forEach((b) => b.classList.toggle('active', b.dataset.v2 === v2));
    }
    refresh();

    // review carousel
    let ri = 0;
    const body = $('#reviewBody');
    function paintReview() {
      const r = REVIEWS[ri % REVIEWS.length];
      body.innerHTML = `<div class="stars">★★★★★</div><p>${esc(r.t)} <strong>- ${esc(r.w)}</strong></p>`;
    }
    if (body) {
      paintReview();
      $('#revPrev').addEventListener('click', () => { ri--; paintReview(); });
      $('#revNext').addEventListener('click', () => { ri++; paintReview(); });
    }
  }

  function wireCheckout() {
    const form = $('#orderForm');
    if (!form) return;
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const f = new FormData(form);
      const lines = cart.map((i) => `- ${P[i.handle].title} (${i.variant}) x${i.qty} = ${money(i.qty * Number(i.price))}`).join('\n');
      const body = [
        'New order from the ZYN website', '',
        'Name: ' + (f.get('name') || ''),
        'Phone: ' + (f.get('phone') || ''),
        'Governorate: ' + (f.get('gov') || ''),
        'Address: ' + (f.get('address') || ''),
        'Notes: ' + (f.get('notes') || ''), '',
        'Items:', lines, '', 'Subtotal: ' + money(cartTotal())
      ].join('\n');
      const mailto = 'mailto:' + D.site.email + '?subject=' + encodeURIComponent('ZYN order') + '&body=' + encodeURIComponent(body);
      window.location.href = mailto;
      toast('Opening your email app to send the order');
    });
  }

  /* ---------- toast ---------- */
  let toastTimer;
  function toast(msg) {
    let t = $('#toast');
    if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
  }

  /* ---------- search ---------- */
  function wireSearch() {
    const panel = $('#searchPanel'), input = $('#search'), results = $('#searchResults');
    $('#searchToggle').addEventListener('click', () => {
      panel.hidden = !panel.hidden;
      if (!panel.hidden) input.focus();
    });
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      if (!q) { results.innerHTML = ''; return; }
      const hits = Object.values(P).filter((p) => p.title.toLowerCase().includes(q));
      results.innerHTML = hits.length
        ? hits.map((p) => `<a class="search-hit" href="${href('/products/' + p.handle)}"><img src="${esc(p.images[0])}" alt=""><span>${esc(p.title)}<br><small>${money(p.price)}</small></span></a>`).join('')
        : '<p class="search-empty">No products found.</p>';
    });
    results.addEventListener('click', (e) => { if (e.target.closest('a')) { panel.hidden = true; } });
  }

  /* ---------- boot ---------- */
  document.addEventListener('DOMContentLoaded', () => {
    paintCount();
    renderDrawer();
    wireSearch();
    $('#cartToggle').addEventListener('click', openDrawer);
    $('#drawerClose').addEventListener('click', closeDrawer);
    $('#overlay').addEventListener('click', closeDrawer);
    $('#menuToggle').addEventListener('click', () => $('#navigation').classList.toggle('open'));
    document.addEventListener('click', (e) => {
      if (e.target.closest('[data-close-drawer]')) { closeDrawer(); }
      if (e.target.closest('.nav-main a')) { $('#navigation').classList.remove('open'); }
    });
    window.addEventListener('hashchange', route);
    route();
  });
})();
