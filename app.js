/* SHOP.CO — frontend connected to the Python + SQLite backend. */

let PRODUCTS = [];
let CART = [];
let WISHLIST = [];
let CURRENT_USER = null;
let ORDERS = [];
let LAST_ORDER = null;

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

async function api(path, options = {}) {
  const settings = { method: options.method || 'GET', credentials: 'same-origin', headers: {} };
  if (options.body !== undefined) {
    settings.headers['Content-Type'] = 'application/json';
    settings.body = JSON.stringify(options.body);
  }
  const response = await fetch(path, settings);
  const contentType = response.headers.get('content-type') || '';
  let result = null;
  if (response.status !== 204) {
    if (contentType.includes('application/json')) {
      result = await response.json();
    } else {
      const responseText = await response.text();
      result = { error: responseText || `Server error (${response.status}).` };
    }
  }
  if (!response.ok) {
    throw new Error(result?.error || `Request failed (${response.status}).`);
  }
  return result;
}

async function syncState() {
  const state = await api('/api/state');
  PRODUCTS = state.products || [];
  CART = state.cart || [];
  WISHLIST = state.wishlist || [];
  CURRENT_USER = state.user || null;
  ORDERS = state.orders || [];
  LAST_ORDER = state.last_order || null;
}

function getCart() { return CART; }
function getWishlist() { return WISHLIST; }
function getProduct(id) { return PRODUCTS.find(product => product.id === id); }
function money(value) { return `$${Number(value).toFixed(0)}`; }
function cartQuantity() { return getCart().reduce((sum, item) => sum + item.qty, 0); }
function subtotal() { return getCart().reduce((sum, item) => sum + (getProduct(item.id)?.price || 0) * item.qty, 0); }
function escapeHtml(value = '') { return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char])); }

function icon(name) {
  const paths = {
    search: '<circle cx="11" cy="11" r="7.2"/><path d="m16.5 16.5 4.2 4.2"/>',
    cart: '<path d="M3 4h2l2.1 10.1a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 1.9-1.4L22 8H6"/><circle cx="10" cy="20" r="1.2"/><circle cx="18" cy="20" r="1.2"/>',
    user: '<circle cx="12" cy="8" r="3.5"/><path d="M4.5 21c.6-4 3.2-6 7.5-6s6.9 2 7.5 6"/>',
    heart: '<path d="M20.8 8.7c0 5.2-8.8 10.3-8.8 10.3S3.2 13.9 3.2 8.7A4.7 4.7 0 0 1 12 6.2a4.7 4.7 0 0 1 8.8 2.5Z"/>',
    menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
    close: '<path d="m6 6 12 12M18 6 6 18"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    minus: '<path d="M5 12h14"/>',
    check: '<path d="m5 12 4 4L19 6"/>'
  };
  return `<svg viewBox="0 0 24 24" aria-hidden="true">${paths[name] || ''}</svg>`;
}

function renderHeader() {
  const user = CURRENT_USER;
  $('#site-header').innerHTML = `
    <div class="announcement"><p>Sign up and get 20% off to your first order. <a href="login.html">Sign Up Now</a></p></div>
    <header class="main-header">
      <div class="container nav-wrap">
        <button class="mobile-menu-button" data-action="toggle-menu" aria-label="Open menu">${icon('menu')}</button>
        <a class="logo" href="index.html">SHOP.CO</a>
        <nav class="nav-links" id="main-nav" aria-label="Main navigation">
          <a href="shop.html">Shop</a><a href="shop.html?category=Sale">On Sale</a><a href="shop.html?category=New">New Arrivals</a><a href="index.html#brands">Brands</a>
          <a class="mobile-only-link" href="about.html">About</a><a class="mobile-only-link" href="contact.html">Contact</a>
        </nav>
        <form class="search-box" id="global-search"><button class="search-submit" type="submit" aria-label="Search">${icon('search')}</button><button class="mobile-search-toggle" type="button" data-action="toggle-search" aria-label="Open search">${icon('search')}</button><input name="q" type="search" placeholder="Search for products..." aria-label="Search for products"></form>
        <div class="header-actions">
          <a href="wishlist.html" class="header-icon" aria-label="Wishlist">${icon('heart')}<span class="count-badge" id="wishlist-count">${getWishlist().length}</span></a>
          <a href="cart.html" class="header-icon" aria-label="Shopping cart">${icon('cart')}<span class="count-badge" id="cart-count">${cartQuantity()}</span></a>
          <a href="${user ? 'account.html' : 'login.html'}" class="header-icon" aria-label="Account">${icon('user')}</a>
        </div>
      </div>
    </header>`;
}

function renderFooter() {
  $('#site-footer').innerHTML = `
    <footer class="site-footer">
      <div class="container">
        <section class="newsletter-box">
          <h2>STAY UPTO DATE ABOUT<br>OUR LATEST OFFERS</h2>
          <form class="newsletter-form" id="newsletter-form"><label class="email-field"><span>✉</span><input type="email" name="email" placeholder="Enter your email address" required></label><button class="button button-light" type="submit">Subscribe to Newsletter</button></form>
        </section>
        <div class="footer-content">
          <div class="footer-about"><a class="logo" href="index.html">SHOP.CO</a><p>We have clothes that suit your style and which you’re proud to wear. From everyday basics to statement pieces.</p><div class="social-links"><a href="contact.html" aria-label="Twitter">t</a><a href="contact.html" aria-label="Facebook">f</a><a href="contact.html" aria-label="Instagram">◎</a></div></div>
          <div class="footer-column"><h3>COMPANY</h3><a href="about.html">About</a><a href="about.html#values">Our values</a><a href="contact.html">Contact</a><a href="contact.html">Careers</a></div>
          <div class="footer-column"><h3>HELP</h3><a href="contact.html">Customer Support</a><a href="contact.html#delivery">Delivery Details</a><a href="contact.html#returns">Returns</a><a href="contact.html">Privacy Policy</a></div>
          <div class="footer-column"><h3>FAQ</h3><a href="account.html">Account</a><a href="account.html#orders">Orders</a><a href="contact.html">Payments</a><a href="contact.html">Size guide</a></div>
          <div class="footer-column"><h3>SHOP</h3><a href="shop.html">All products</a><a href="shop.html?category=T-shirts">T-shirts</a><a href="shop.html?category=Shirts">Shirts</a><a href="shop.html?category=Jeans">Jeans</a></div>
        </div>
        <div class="footer-bottom"><p>Shop.co © 2026, All Rights Reserved</p><div class="payment-methods"><span>VISA</span><span class="mastercard">●●</span><span>PayPal</span><span>G Pay</span></div></div>
      </div>
    </footer>`;
}

function productCard(product) {
  const saved = getWishlist().includes(product.id);
  return `<article class="product-card">
    <div class="product-image-wrap">
      <a class="product-image" href="product.html?id=${product.id}"><img src="assets/${product.image}" alt="${escapeHtml(product.name)}" loading="lazy"></a>
      ${product.tag ? `<span class="product-tag">${escapeHtml(product.tag)}</span>` : ''}
      <button type="button" class="wish-button ${saved ? 'is-active' : ''}" data-action="wishlist-toggle" data-id="${escapeHtml(product.id)}" aria-label="${saved ? 'Remove from' : 'Add to'} wishlist" aria-pressed="${saved}" title="${saved ? 'Remove from wishlist' : 'Add to wishlist'}">${icon('heart')}</button>
    </div>
    <a class="product-title" href="product.html?id=${product.id}">${escapeHtml(product.name)}</a>
    <div class="product-rating"><img src="assets/${product.ratingImage}" alt="${product.rating} out of 5"><span>${product.rating}/5</span></div>
    <div class="product-price">${money(product.price)} ${product.oldPrice ? `<del>${money(product.oldPrice)}</del><span class="discount">-${Math.round((1 - product.price / product.oldPrice) * 100)}%</span>` : ''}</div>
    <button class="quick-add" data-action="quick-add" data-id="${product.id}">Add to cart</button>
  </article>`;
}

function productGrid(products, emptyText = 'No products found.') {
  return products.length ? `<div class="product-grid">${products.map(productCard).join('')}</div>` : `<div class="empty-state"><div class="empty-icon">⌕</div><h2>${emptyText}</h2><p>Try changing your search or filters.</p><a class="button button-dark" href="shop.html">Browse all products</a></div>`;
}

function renderHome() {
  const arrivals = PRODUCTS.slice(0, 3);
  const top = PRODUCTS.slice(3);
  $('#page-content').innerHTML = `
    <section class="hero"><div class="container hero-content"><div class="hero-copy"><h1>FIND CLOTHES THAT MATCHES YOUR STYLE</h1><p>Browse through our diverse range of meticulously crafted garments, designed to bring out your individuality and cater to your sense of style.</p><a class="button button-dark" href="shop.html">Shop Now</a><div class="stats"><div><strong>200+</strong><span>International Brands</span></div><div><strong>2,000+</strong><span>High-Quality Products</span></div><div><strong>30,000+</strong><span>Happy Customers</span></div></div></div></div></section>
    <section class="brand-strip" id="brands"><div class="container brand-list"><img src="assets/versace-logo.png" alt="Versace"><img src="assets/zara-logo.png" alt="Zara"><img src="assets/gucci-logo.png" alt="Gucci"><span>PRADA</span><span class="calvin-klein">Calvin Klein</span></div></section>
    <section class="container products-section" id="new-arrivals"><div class="section-heading"><h2>NEW ARRIVALS</h2><a href="shop.html?category=New">Shop all ${icon('arrow')}</a></div>${productGrid(arrivals)}<a class="button button-outline view-all" href="shop.html?category=New">View All</a></section>
    <div class="container section-divider"></div>
    <section class="container products-section" id="top-selling"><div class="section-heading"><h2>TOP SELLING</h2><a href="shop.html">Shop all ${icon('arrow')}</a></div>${productGrid(top)}<a class="button button-outline view-all" href="shop.html">View All</a></section>
    <section class="container style-section"><img src="assets/dress-styles.png" alt="Browse by dress style"><a class="style-overlay-link casual" href="shop.html?category=T-shirts" aria-label="Shop casual styles"></a><a class="style-overlay-link formal" href="shop.html?category=Shirts" aria-label="Shop formal styles"></a><a class="style-overlay-link party" href="shop.html?category=Sale" aria-label="Shop party styles"></a><a class="style-overlay-link gym" href="shop.html?category=Shorts" aria-label="Shop gym styles"></a></section>
    <section class="container reviews-section"><div class="section-heading"><h2>OUR HAPPY CUSTOMERS</h2><div class="review-controls"><button data-action="review-prev" aria-label="Previous reviews">←</button><button data-action="review-next" aria-label="Next reviews">→</button></div></div><div class="reviews-grid" id="reviews-grid"><img src="assets/review-sarah.png" alt="Customer review from Sarah"><img src="assets/review-alex.png" alt="Customer review from Alex"></div></section>`;
}

function renderShop() {
  const params = new URLSearchParams(location.search);
  const q = params.get('q') || '';
  const category = params.get('category') || 'All';
  const categoryOptions = ['All', 'T-shirts', 'Shirts', 'Jeans', 'Shorts', 'Sale', 'New'];
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>Shop</span></div><div class="shop-layout"><aside class="filters-panel"><div class="filter-heading"><h2>Filters</h2><span>☷</span></div><div class="filter-group"><h3>Categories</h3>${categoryOptions.map(option => `<a class="filter-link ${category === option ? 'active' : ''}" href="shop.html${option === 'All' ? '' : `?category=${encodeURIComponent(option)}`}">${option === 'All' ? 'All products' : option}</a>`).join('')}</div><div class="filter-group"><h3>Price range</h3><div class="price-range"><label>Min <input id="min-price" type="number" min="0" value="0"></label><label>Max <input id="max-price" type="number" min="0" value="250"></label></div><button class="filter-apply" data-action="apply-filters">Apply price</button></div><div class="filter-group"><h3>Availability</h3><label class="check-row"><input id="sale-only" type="checkbox" ${category === 'Sale' ? 'checked' : ''}> On sale</label></div></aside><section class="shop-main"><div class="shop-title-row"><div><h1>${category === 'All' ? 'All Products' : escapeHtml(category)}</h1><p id="result-count"></p></div><label class="sort-field">Sort by <select id="sort-products"><option value="featured">Most relevant</option><option value="price-low">Price: low to high</option><option value="price-high">Price: high to low</option><option value="rating">Top rated</option></select></label></div><div class="shop-search"><span>${icon('search')}</span><input id="shop-search-input" type="search" value="${escapeHtml(q)}" placeholder="Search products..."><button data-action="clear-search">Clear</button></div><div id="shop-products"></div></section></div></div>`;
  renderShopProducts(category, q);
}

function renderShopProducts(initialCategory = (new URLSearchParams(location.search).get('category') || 'All'), initialQuery = (new URLSearchParams(location.search).get('q') || '')) {
  const container = $('#shop-products');
  if (!container) return;
  let products = [...PRODUCTS];
  const category = $('#shop-category')?.value || initialCategory;
  const query = ($('#shop-search-input')?.value || initialQuery).trim().toLowerCase();
  if (category === 'Sale' || $('#sale-only')?.checked) products = products.filter(item => item.oldPrice);
  else if (category === 'New') products = products.filter(item => item.tag === 'New');
  else if (category !== 'All') products = products.filter(item => item.category === category);
  if (query) products = products.filter(item => `${item.name} ${item.category} ${item.color}`.toLowerCase().includes(query));
  const min = Number($('#min-price')?.value || 0);
  const max = Number($('#max-price')?.value || 250);
  products = products.filter(item => item.price >= min && item.price <= max);
  const sort = $('#sort-products')?.value || 'featured';
  if (sort === 'price-low') products.sort((a, b) => a.price - b.price);
  if (sort === 'price-high') products.sort((a, b) => b.price - a.price);
  if (sort === 'rating') products.sort((a, b) => Number(b.rating) - Number(a.rating));
  $('#result-count').textContent = `${products.length} ${products.length === 1 ? 'product' : 'products'} found`;
  container.innerHTML = productGrid(products, 'No matching products');
}

function renderProduct() {
  const requestedId = new URLSearchParams(location.search).get('id');
  const product = getProduct(requestedId) || PRODUCTS[0];
  if (!product) {
    $('#page-content').innerHTML = `<div class="container page-shell"><div class="empty-state"><h2>Product not found</h2><p>This product may have been removed from the catalogue.</p><a class="button button-dark" href="shop.html">Browse Products</a></div></div>`;
    return;
  }
  const related = PRODUCTS.filter(item => item.id !== product.id).slice(0, 3);
  const isSaved = getWishlist().includes(product.id);
  const colorOptions = [...new Set([product.color, 'Black', 'Navy', 'Grey'])].slice(0, 3);
  const swatchColors = { 'Black':'#222222', 'Navy':'#263b5d', 'Grey':'#a5a5a5', 'Blue':'#355b88', 'Orange':'#d87537', 'Red / Navy':'#7d3944', 'Green / White':'#73896f' };
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><a href="shop.html">Shop</a><span>/</span><span>${escapeHtml(product.name)}</span></div><section class="product-detail"><div class="detail-image"><img src="assets/${product.image}" alt="${escapeHtml(product.name)}"></div><div class="detail-info"><span class="eyebrow">${escapeHtml(product.tag || 'SHOP.CO COLLECTION')}</span><h1>${escapeHtml(product.name)}</h1><div class="product-rating large"><img src="assets/${product.ratingImage}" alt="${product.rating} out of 5"><span>${product.rating}/5</span></div><div class="detail-price">${money(product.price)} ${product.oldPrice ? `<del>${money(product.oldPrice)}</del><span class="discount">-${Math.round((1-product.price/product.oldPrice)*100)}%</span>` : ''}</div><p class="detail-description">${escapeHtml(product.description)}</p><div class="detail-option"><h3>Select Size</h3><div class="size-options">${product.sizes.map((size, index) => `<button class="size-chip ${index === 2 || (product.sizes.length < 3 && index === 0) ? 'selected' : ''}" data-size="${size}">${size}</button>`).join('')}</div></div><div class="detail-option"><h3>Colour: <span id="selected-color">${escapeHtml(product.color)}</span></h3><div class="color-dot-row">${colorOptions.map((color, index) => `<button type="button" class="color-dot ${index === 0 ? 'chosen' : ''}" data-color="${escapeHtml(color)}" style="--swatch:${swatchColors[color] || '#777'}" aria-label="${escapeHtml(color)}"></button>`).join('')}</div></div><div class="detail-actions"><div class="quantity-control"><button data-action="detail-qty-minus" aria-label="Decrease">−</button><span id="detail-qty">1</span><button data-action="detail-qty-plus" aria-label="Increase">+</button></div><button class="button button-dark add-detail" data-action="detail-add" data-id="${product.id}">Add to Cart</button><button type="button" class="detail-wish ${isSaved ? 'is-active' : ''}" data-action="wishlist-toggle" data-id="${escapeHtml(product.id)}" aria-label="Toggle wishlist" aria-pressed="${isSaved}" title="${isSaved ? 'Remove from wishlist' : 'Add to wishlist'}">${icon('heart')}</button></div><div class="detail-benefits"><p>✓ Free delivery on orders over $200</p><p>✓ Easy returns within 30 days</p><p>✓ Secure checkout</p></div></div></section><section class="container products-section related-section"><h2>YOU MIGHT ALSO LIKE</h2>${productGrid(related)}</section></div>`;
}

function cartRow(item) {
  const product = getProduct(item.id);
  if (!product) return '';
  return `<article class="cart-item"><a href="product.html?id=${product.id}" class="cart-item-image"><img src="assets/${product.image}" alt="${escapeHtml(product.name)}"></a><div class="cart-item-info"><a href="product.html?id=${product.id}" class="cart-item-name">${escapeHtml(product.name)}</a><p>Size: ${escapeHtml(item.size || 'M')}</p><p>Colour: ${escapeHtml(item.color || product.color)}</p><strong>${money(product.price)}</strong></div><div class="cart-item-actions"><button class="remove-item" data-action="remove-cart" data-cart-item-id="${item.cart_item_id}" aria-label="Remove">${icon('trash')}</button><div class="quantity-control"><button data-action="cart-minus" data-cart-item-id="${item.cart_item_id}" aria-label="Decrease">−</button><span>${item.qty}</span><button data-action="cart-plus" data-cart-item-id="${item.cart_item_id}" aria-label="Increase">+</button></div></div></article>`;
}

function renderCart() {
  const cart = getCart();
  const total = subtotal();
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>Your Cart</span></div><h1 class="page-title">YOUR CART</h1>${cart.length ? `<div class="cart-layout"><section class="cart-list">${cart.map(cartRow).join('')}</section><aside class="summary-card"><h2>Order Summary</h2><div class="summary-line"><span>Subtotal</span><strong>${money(total)}</strong></div><div class="summary-line"><span>Discount</span><strong class="muted">${money(0)}</strong></div><div class="summary-line"><span>Delivery</span><strong>${total >= 200 ? 'Free' : money(10)}</strong></div><div class="summary-total"><span>Total</span><strong>${money(total + (total >= 200 ? 0 : 10))}</strong></div><form class="promo-form" id="promo-form"><input type="text" placeholder="Add promo code" aria-label="Promo code"><button type="submit">Apply</button></form><a class="button button-dark full-width" href="checkout.html">Go to Checkout ${icon('arrow')}</a><p class="secure-note">Secure checkout · Demo store</p></aside></div>` : `<div class="empty-state cart-empty"><div class="empty-icon">${icon('cart')}</div><h2>Your cart is empty</h2><p>Looks like you haven't added anything yet.</p><a href="shop.html" class="button button-dark">Start Shopping</a></div>`}</div>`;
}

function renderWishlist() {
  const ids = getWishlist();
  const products = ids.map(getProduct).filter(Boolean);
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>Wishlist</span></div><div class="page-title-row"><h1 class="page-title">YOUR WISHLIST</h1><span class="muted">${products.length} saved</span></div>${products.length ? productGrid(products) : `<div class="empty-state"><div class="empty-icon">${icon('heart')}</div><h2>Your wishlist is waiting</h2><p>Save the items you love and come back to them later.</p><a href="shop.html" class="button button-dark">Explore Products</a></div>`}</div>`;
}

function renderCheckout() {
  const cart = getCart();
  const total = subtotal() + (subtotal() >= 200 ? 0 : 10);
  const user = CURRENT_USER;
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><a href="cart.html">Cart</a><span>/</span><span>Checkout</span></div><h1 class="page-title">CHECKOUT</h1>${cart.length ? `<div class="checkout-layout"><form id="checkout-form" class="checkout-form panel"><h2>Shipping information</h2><div class="form-grid"><label>First name<input name="firstName" required value="${escapeHtml(user?.name?.split(' ')[0] || '')}" placeholder="First name"></label><label>Last name<input name="lastName" required placeholder="Last name"></label><label class="span-2">Email address<input name="email" type="email" required value="${escapeHtml(user?.email || '')}" placeholder="you@example.com"></label><label class="span-2">Street address<input name="address" required placeholder="Street and building"></label><label>City<input name="city" required placeholder="Almaty"></label><label>Postal code<input name="zip" required placeholder="050000"></label><label class="span-2">Phone number<input name="phone" type="tel" required placeholder="+7 (___) ___-__-__"></label></div><h2 class="payment-title">Payment method</h2><label class="payment-option"><input type="radio" name="payment" value="Card" checked><span><strong>Card</strong><small>Demo payment — no real charge</small></span><span class="payment-pills">VISA · MC</span></label><label class="payment-option"><input type="radio" name="payment" value="Cash on delivery"><span><strong>Cash on delivery</strong><small>Pay when your order arrives</small></span></label><p class="demo-warning">This is a front-end demo. Do not enter real card details.</p><button class="button button-dark full-width" type="submit">Place Order · ${money(total)}</button></form><aside class="summary-card checkout-summary"><h2>Your Order</h2>${cart.map(item => { const p = getProduct(item.id); return p ? `<div class="checkout-product"><img src="assets/${p.image}" alt=""><div><strong>${escapeHtml(p.name)}</strong><small>Qty: ${item.qty} · Size: ${escapeHtml(item.size || 'M')}</small></div><b>${money(p.price * item.qty)}</b></div>` : ''; }).join('')}<div class="summary-line"><span>Subtotal</span><strong>${money(subtotal())}</strong></div><div class="summary-line"><span>Delivery</span><strong>${subtotal() >= 200 ? 'Free' : money(10)}</strong></div><div class="summary-total"><span>Total</span><strong>${money(total)}</strong></div></aside></div>` : `<div class="empty-state"><h2>Nothing to checkout yet</h2><p>Add a few items to your cart first.</p><a href="shop.html" class="button button-dark">Go Shopping</a></div>`}</div>`;
}

function renderLogin() {
  const user = CURRENT_USER;
  $('#page-content').innerHTML = `<div class="container auth-page"><div class="auth-card"><a class="logo" href="index.html">SHOP.CO</a><h1>Welcome back</h1><p class="auth-subtitle">Sign in or create a demo account to view your orders.</p>${user ? `<div class="signed-in-note"><span class="success-icon">✓</span><p>You're signed in as <strong>${escapeHtml(user.email)}</strong>.</p><a class="button button-dark full-width" href="account.html">Go to My Account</a><button class="text-button" data-action="logout">Sign out</button></div>` : `<div class="auth-tabs"><button class="auth-tab active" data-auth-tab="login">Sign In</button><button class="auth-tab" data-auth-tab="register">Create Account</button></div><form id="login-form" class="auth-form"><label>Email address<input type="email" name="email" placeholder="you@example.com" required></label><label>Password<input type="password" name="password" placeholder="Enter your password" minlength="6" required></label><button class="button button-dark full-width" type="submit">Sign In</button><p class="auth-hint">Your password must contain at least 6 characters.</p></form><form id="register-form" class="auth-form hidden"><label>Full name<input type="text" name="name" placeholder="Your name" required></label><label>Email address<input type="email" name="email" placeholder="you@example.com" required></label><label>Password<input type="password" name="password" placeholder="At least 6 characters" minlength="6" required></label><button class="button button-dark full-width" type="submit">Create Account</button><p class="auth-hint">Your account is saved in the SQLite database.</p></form>`}</div></div>`;
}

function renderAccount() {
  const user = CURRENT_USER;
  const orders = ORDERS;
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>My Account</span></div>${user ? `<div class="account-heading"><div><span class="eyebrow">WELCOME BACK</span><h1>${escapeHtml(user.name || user.email.split('@')[0])}</h1><p>${escapeHtml(user.email)}</p></div><button class="button button-outline" data-action="logout">Sign Out</button></div><div class="account-grid"><aside class="account-menu"><a class="active" href="account.html">Profile overview</a><a href="#orders">My orders (${orders.length})</a><a href="wishlist.html">My wishlist</a><a href="contact.html">Help & Support</a></aside><section class="account-content"><div class="account-stat-row"><div class="account-stat"><span>Orders placed</span><strong>${orders.length}</strong></div><div class="account-stat"><span>Wishlist items</span><strong>${getWishlist().length}</strong></div><div class="account-stat"><span>Cart items</span><strong>${cartQuantity()}</strong></div></div><div class="orders-block" id="orders"><div class="section-heading"><h2>MY ORDERS</h2><a href="shop.html">Continue shopping ${icon('arrow')}</a></div>${orders.length ? orders.map(order => `<article class="order-card"><div><strong>Order #${escapeHtml(order.id)}</strong><p>${new Date(order.date).toLocaleDateString()} · ${order.items.length} item(s)</p></div><div class="order-status">${escapeHtml(order.status)}</div><strong>${money(order.total)}</strong></article>`).join('') : `<div class="empty-orders"><p>You haven't placed any orders yet.</p><a href="shop.html">Discover the collection ${icon('arrow')}</a></div>`}</div></section></div>` : `<div class="empty-state"><div class="empty-icon">${icon('user')}</div><h2>Sign in to your account</h2><p>View your orders and manage your wishlist.</p><a href="login.html" class="button button-dark">Sign In</a></div>`}</div>`;
}

function renderAbout() {
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>About Us</span></div><section class="editorial-hero"><span class="eyebrow">OUR STORY</span><h1>STYLE SHOULD FEEL LIKE <span>YOU.</span></h1><p>SHOP.CO is a simple idea: everyday clothing should be comfortable, expressive and easy to make your own.</p><a class="button button-dark" href="shop.html">Explore the Collection</a></section><section class="about-columns" id="values"><div><span class="eyebrow">WHAT WE BELIEVE</span><h2>Good style starts with feeling good.</h2></div><div><p>We bring together versatile essentials and statement pieces that work in real life. Our collection is designed to mix, match and move with you.</p><p>We believe shopping should be clear and enjoyable — from discovering a product to receiving your order. This demo storefront shows how those pieces fit together.</p></div></section><div class="about-feature-grid"><article><strong>01</strong><h3>Everyday comfort</h3><p>Easy pieces made for your daily routine.</p></article><article><strong>02</strong><h3>Personal expression</h3><p>Styles that leave room for your own taste.</p></article><article><strong>03</strong><h3>Simple shopping</h3><p>A straightforward experience from browse to checkout.</p></article></div><section class="about-cta"><h2>Find your next favourite.</h2><a class="button button-dark" href="shop.html">Shop Now</a></section></div>`;
}

function renderContact() {
  $('#page-content').innerHTML = `<div class="container page-shell"><div class="breadcrumbs"><a href="index.html">Home</a><span>/</span><span>Contact</span></div><div class="contact-heading"><span class="eyebrow">WE'RE HERE TO HELP</span><h1>GET IN TOUCH</h1><p>Have a question about an order, sizing or delivery? Send us a message.</p></div><div class="contact-layout"><form class="panel contact-form" id="contact-form"><h2>Send us a message</h2><label>Your name<input name="name" required placeholder="Your name"></label><label>Email address<input name="email" type="email" required placeholder="you@example.com"></label><label>Subject<select name="subject"><option>Order question</option><option>Product and sizing</option><option>Delivery and returns</option><option>Other</option></select></label><label>Message<textarea name="message" rows="5" required placeholder="How can we help?"></textarea></label><button class="button button-dark" type="submit">Send Message</button></form><aside class="contact-info"><div><h3>Email</h3><p>support@shopco.example</p><small>We usually reply within 1–2 business days.</small></div><div><h3>Customer care</h3><p>Monday – Friday</p><small>09:00 – 18:00 (local time)</small></div><div id="delivery"><h3>Delivery</h3><p>Standard delivery: 3–7 business days.</p><small>Free delivery on orders over $200.</small></div><div id="returns"><h3>Returns</h3><p>Easy returns within 30 days.</p><small>Keep your order confirmation for reference.</small></div></aside></div></div>`;
}

function renderConfirmation() {
  const order = LAST_ORDER;
  $('#page-content').innerHTML = `<div class="container page-shell confirmation-page"><div class="success-large">✓</div><span class="eyebrow">ORDER PLACED</span><h1>THANK YOU FOR YOUR ORDER!</h1><p>Your order has been saved in the SHOP.CO database.</p>${order ? `<div class="confirmation-card"><div><span>Order number</span><strong>#${escapeHtml(order.id)}</strong></div><div><span>Order total</span><strong>${money(order.total)}</strong></div><div><span>Status</span><strong class="order-status">${escapeHtml(order.status)}</strong></div></div>` : ''}<a class="button button-dark" href="account.html">View My Orders</a><a class="back-shop" href="shop.html">Continue shopping</a></div>`;
}

function refreshHeaderCounts() {
  const cart = $('#cart-count'); const wishlist = $('#wishlist-count');
  if (cart) cart.textContent = cartQuantity();
  if (wishlist) wishlist.textContent = getWishlist().length;
}

function showToast(message) {
  let toast = $('#toast');
  if (!toast) { toast = document.createElement('div'); toast.id = 'toast'; toast.className = 'toast'; document.body.appendChild(toast); }
  toast.textContent = message; toast.classList.add('show');
  clearTimeout(showToast.timer); showToast.timer = setTimeout(() => toast.classList.remove('show'), 2400);
}

async function addToCart(id, qty = 1, size = 'M', selectedColor = null) {
  const product = getProduct(id);
  if (!product) return;
  const color = selectedColor || product.color;
  await api('/api/cart', { method: 'POST', body: { id, qty, size, color } });
  await syncState();
  refreshHeaderCounts();
  showToast(`${product.name} added to cart`);
}

function refreshWishlistButtons() {
  const savedIds = new Set(getWishlist());
  $$('[data-action="wishlist-toggle"]').forEach(button => {
    const saved = savedIds.has(button.dataset.id);
    button.classList.toggle('is-active', saved);
    button.setAttribute('aria-pressed', String(saved));
    button.setAttribute('aria-label', saved ? 'Remove from wishlist' : 'Add to wishlist');
    button.title = saved ? 'Remove from wishlist' : 'Add to wishlist';
  });
}

async function toggleWishlist(id) {
  const result = await api('/api/wishlist', { method: 'POST', body: { id } });
  await syncState();
  refreshHeaderCounts();
  showToast(result.message);
  if (document.body.dataset.page === 'wishlist') renderWishlist();
  else refreshWishlistButtons();
}

async function updateCart(cartItemId, change) {
  const item = getCart().find(entry => entry.cart_item_id === cartItemId);
  if (!item) return;
  const nextQuantity = item.qty + change;
  if (nextQuantity <= 0) {
    await api(`/api/cart/${cartItemId}`, { method: 'DELETE' });
  } else {
    await api(`/api/cart/${cartItemId}`, { method: 'PATCH', body: { qty: nextQuantity } });
  }
  await syncState();
  refreshHeaderCounts();
  renderCart();
}

function getSelectedSize() { return $('.size-chip.selected')?.dataset.size || 'M'; }
function getSelectedColor() { return $('.color-dot.chosen')?.dataset.color || null; }

async function handleClick(event) {
  const actionElement = event.target.closest('[data-action]');
  if (!actionElement) {
    const size = event.target.closest('[data-size]');
    if (size) { $$('.size-chip').forEach(button => button.classList.remove('selected')); size.classList.add('selected'); }
    const color = event.target.closest('[data-color]');
    if (color) { $$('.color-dot').forEach(button => button.classList.remove('chosen')); color.classList.add('chosen'); if ($('#selected-color')) $('#selected-color').textContent = color.dataset.color; }
    return;
  }
  const { action, id, cartItemId } = actionElement.dataset;
  try {
    if (action === 'toggle-menu') $('#main-nav')?.classList.toggle('is-open');
    if (action === 'toggle-search') { const form = $('#global-search'); form?.classList.toggle('is-open'); if (form?.classList.contains('is-open')) $('#global-search input')?.focus(); }
    if (action === 'quick-add') await addToCart(id, 1, getProduct(id)?.sizes.includes('M') ? 'M' : getProduct(id)?.sizes[0]);
    if (action === 'wishlist-toggle') {
      actionElement.disabled = true;
      try {
        await toggleWishlist(id);
      } finally {
        actionElement.disabled = false;
      }
    }
    if (action === 'cart-plus') await updateCart(Number(cartItemId), 1);
    if (action === 'cart-minus') await updateCart(Number(cartItemId), -1);
    if (action === 'remove-cart') {
      await api(`/api/cart/${Number(cartItemId)}`, { method: 'DELETE' });
      await syncState(); refreshHeaderCounts(); renderCart();
    }
    if (action === 'detail-qty-plus') { const el = $('#detail-qty'); el.textContent = Math.min(99, Number(el.textContent) + 1); }
    if (action === 'detail-qty-minus') { const el = $('#detail-qty'); el.textContent = Math.max(1, Number(el.textContent) - 1); }
    if (action === 'detail-add') await addToCart(id, Number($('#detail-qty')?.textContent || 1), getSelectedSize(), getSelectedColor());
    if (action === 'clear-search') { $('#shop-search-input').value = ''; renderShopProducts(new URLSearchParams(location.search).get('category') || 'All', ''); }
    if (action === 'apply-filters') renderShopProducts();
    if (action === 'logout') {
      await api('/api/logout', { method: 'POST' });
      await syncState(); showToast('You have signed out'); renderLogin(); renderHeader();
    }
    if (action === 'review-next' || action === 'review-prev') {
      const grid = $('#reviews-grid'); if (!grid) return;
      const cards = [...grid.children];
      if (cards.length > 1) {
        if (action === 'review-next') grid.append(cards[0]);
        else grid.prepend(cards[cards.length - 1]);
      }
    }
  } catch (error) {
    showToast(error.message);
  }
}

function handleChange(event) {
  if (['sort-products', 'sale-only', 'min-price', 'max-price'].includes(event.target.id)) renderShopProducts();
  if (event.target.id === 'shop-search-input') renderShopProducts();
}

async function handleSubmit(event) {
  const form = event.target;
  try {
    if (form.id === 'global-search') {
      event.preventDefault(); const value = new FormData(form).get('q').trim(); location.href = `shop.html${value ? `?q=${encodeURIComponent(value)}` : ''}`;
    }
    if (form.id === 'newsletter-form') {
      event.preventDefault(); const data = new FormData(form);
      const result = await api('/api/newsletter', { method: 'POST', body: { email: data.get('email') } });
      showToast(result.message); form.reset();
    }
    if (form.id === 'promo-form') { event.preventDefault(); showToast('No demo promo codes are active right now.'); }
    if (form.id === 'contact-form') {
      event.preventDefault(); const data = new FormData(form);
      const result = await api('/api/contact', { method: 'POST', body: Object.fromEntries(data.entries()) });
      showToast(result.message); form.reset();
    }
    if (form.id === 'login-form') {
      event.preventDefault(); const data = new FormData(form);
      await api('/api/login', { method: 'POST', body: { email: data.get('email'), password: data.get('password') } });
      await syncState(); showToast('Signed in successfully'); location.href = 'account.html';
    }
    if (form.id === 'register-form') {
      event.preventDefault(); const data = new FormData(form);
      await api('/api/register', { method: 'POST', body: { name: data.get('name'), email: data.get('email'), password: data.get('password') } });
      await syncState(); showToast('Account created'); location.href = 'account.html';
    }
    if (form.id === 'checkout-form') {
      event.preventDefault();
      if (!getCart().length) return;
      const submitButton = form.querySelector('button[type="submit"]');
      if (submitButton?.disabled) return;
      if (submitButton) { submitButton.disabled = true; submitButton.textContent = 'Placing order...'; }
      try {
        const data = new FormData(form);
        const result = await api('/api/orders', { method: 'POST', body: Object.fromEntries(data.entries()) });
        await syncState();
        showToast(`Order ${result.order.id} saved`);
        location.href = 'confirmation.html';
      } finally {
        if (submitButton) { submitButton.disabled = false; submitButton.textContent = 'Place Order'; }
      }
    }
  } catch (error) {
    showToast(error.message);
  }
}

function handleAuthTabs(event) {
  const tab = event.target.closest('[data-auth-tab]'); if (!tab) return;
  const mode = tab.dataset.authTab;
  $$('.auth-tab').forEach(button => button.classList.toggle('active', button === tab));
  $('#login-form')?.classList.toggle('hidden', mode !== 'login');
  $('#register-form')?.classList.toggle('hidden', mode !== 'register');
}

async function initPage() {
  document.addEventListener('click', handleClick);
  document.addEventListener('change', handleChange);
  document.addEventListener('input', event => { if (event.target.id === 'shop-search-input') renderShopProducts(); });
  document.addEventListener('submit', handleSubmit);
  document.addEventListener('click', handleAuthTabs);

  try {
    await syncState();
    renderHeader(); renderFooter();
    const page = document.body.dataset.page || 'home';
    const renderers = { home: renderHome, shop: renderShop, product: renderProduct, cart: renderCart, wishlist: renderWishlist, checkout: renderCheckout, login: renderLogin, account: renderAccount, about: renderAbout, contact: renderContact, confirmation: renderConfirmation };
    (renderers[page] || renderHome)();
    refreshHeaderCounts();
  } catch (error) {
    $('#page-content').innerHTML = `<div class="container page-shell"><div class="empty-state"><h2>Could not connect to the SHOP.CO server</h2><p>${escapeHtml(error.message)}</p><p>Start the project with <strong>python app.py</strong> and refresh this page.</p></div></div>`;
  }
}

document.addEventListener('DOMContentLoaded', initPage);
