(() => {
  const links = [
    ['/shop', 'Groceries & More'], ['/food#shop', 'Order Food'],
    ['/cold-store#shop', 'Cold Store'], ['/shop?offers=1#shop', 'Offers & Deals'],
    ['/wholesale', 'Wholesale'], ['/laundry#book', 'Laundry Services'],
    ['/equipment#book', 'Tools & Rentals'], ['/apartments', 'Apartments for Rent'],
    ['/home-maintenance', 'Home Repairs'], ['/track-order', 'Track Order'],
    ['/contact', 'Contact Us']
  ];
  function render() {
    let mount = document.querySelector('[data-customer-header]');
    const previous = document.querySelector('.site-header');
    const basket = previous?.querySelector('#cartToggleBtn');
    if (!mount && previous) {
      mount = document.createElement('div');
      mount.setAttribute('data-customer-header', '');
      previous.replaceWith(mount);
    }
    if (!mount || mount.dataset.ready) return;
    mount.dataset.ready = 'true';
    document.body.classList.add('customer-retail');
    if (!document.querySelector('[data-retail-styles]')) {
      const style = document.createElement('link');
      style.rel = 'stylesheet';
      style.href = '/website/retail.css?v=retail-1';
      style.dataset.retailStyles = '';
      document.head.append(style);
    }
    const params = new URLSearchParams(location.search);
    const cold = location.pathname === '/cold-store' || params.get('frozen') === '1';
    const deals = !cold && params.get('offers') === '1';
    mount.innerHTML = `<div class="customer-utility"><span>Pickup in Medie <span aria-hidden="true">·</span> Delivery on request <span aria-hidden="true">·</span> Cash &amp; MoMo</span><nav aria-label="Customer and portal links"><a href="/vacancies">Careers</a><details><summary>Staff portal</summary><div><a href="/operations/">Open Staff App</a><a href="/tenant/login">Tenant portal</a></div></details></nav></div>
      <header class="customer-header"><a class="customer-brand" href="/"><img src="/assets/oneroot-icon-transparent.png" alt="OneRoot Essentials mark"><span><strong>OneRoot Essentials</strong><small>Daily essentials. Local service.</small></span></a><form class="customer-search" action="/shop" method="get" role="search"><label class="customer-sr-only" for="customerSearch">Search OneRoot products</label><input id="customerSearch" name="q" type="search" placeholder="Search groceries, products and essentials"><button type="submit">Search</button></form><div class="customer-actions"><button type="button" class="customer-menu-toggle" aria-controls="customerNavigation" aria-expanded="false">Menu</button><span data-customer-basket></span></div><nav id="customerNavigation" class="customer-nav" aria-label="Primary">${links.map(([href, label]) => {
        const target = href.split('#')[0].split('?')[0];
        const active = href.includes('offers=1') ? deals : target === '/cold-store' ? cold : target === location.pathname && !deals && !cold;
        return `<a href="${href}"${label === 'Offers & Deals' ? ' class="customer-offer"' : ''}${active ? ' aria-current="page"' : ''}>${label.replace(/&/g, '&amp;')}</a>`;
      }).join('')}</nav></header>`;
    mount.querySelector('input').value = params.get('q') || '';
    const basketMount = mount.querySelector('[data-customer-basket]');
    if (basket) basketMount.append(basket);
    else basketMount.innerHTML = '<a class="customer-shop" href="/shop#shop">Cart</a>';
    const track = document.createElement('a');
    track.href = '/track-order';
    track.className = 'customer-track';
    track.textContent = 'Track Order';
    mount.querySelector('.customer-actions').prepend(track);
    const portals = document.createElement('div');
    portals.className = 'customer-more-portals';
    portals.innerHTML = '<a href="/vacancies">Careers</a><a href="/operations/">Staff App</a><a href="/tenant/login">Tenant portal</a>';
    mount.querySelector('header').append(portals);
    const bottom = document.createElement('nav');
    bottom.className = 'customer-bottom-nav';
    bottom.setAttribute('aria-label', 'Mobile shopping');
    const icon = paths => `<svg viewBox="0 0 24 24" width="23" height="23" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
    bottom.innerHTML = `<a href="/"${location.pathname === '/' ? ' aria-current="page"' : ''}>${icon('<path d="m3 10 9-7 9 7v11H7V10h10v11"/>')}Home</a><a href="/shop">${icon('<rect x="4" y="7" width="16" height="14" rx="2"/><path d="M8 7V5a4 4 0 0 1 8 0v2"/>')}Shop</a><a class="customer-bottom-offers" href="/shop?offers=1#shop">${icon('<path d="m5 19 14-14"/><circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/>')}Offers</a><button type="button" data-bottom-cart>${icon('<path d="M2 3h3l3 13h12l2-9H6"/><circle cx="10" cy="21" r="1"/><circle cx="19" cy="21" r="1"/>')}Cart</button><button type="button" data-bottom-more aria-controls="customerNavigation" aria-expanded="false">${icon('<path d="M4 6h16M4 12h16M4 18h16"/>')}More</button>`;
    document.body.append(bottom);
    bottom.querySelector('[data-bottom-cart]').addEventListener('click', () => {
      if (basket) basket.click();
      else location.href = '/shop#shop';
    });
    function setMenu(open) {
      mount.querySelector('.customer-menu-toggle').setAttribute('aria-expanded', String(open));
      bottom.querySelector('[data-bottom-more]').setAttribute('aria-expanded', String(open));
      mount.classList.toggle('customer-menu-open', open);
    }
    bottom.querySelector('[data-bottom-more]').addEventListener('click', event => {
      const open = event.currentTarget.getAttribute('aria-expanded') !== 'true';
      setMenu(open);
      if (open) mount.scrollIntoView({block: 'start', behavior: 'auto'});
    });
    mount.querySelector('.customer-menu-toggle').addEventListener('click', event => {
      const open = event.currentTarget.getAttribute('aria-expanded') !== 'true';
      setMenu(open);
    });
  }
  window.OneRootCustomerHeader = {render};
  document.addEventListener('DOMContentLoaded', () => {
    if (!document.body.classList.contains('customer-retail') || document.querySelector('.site-footer')) return;
    let footer = document.querySelector('footer');
    if (!footer) { footer = document.createElement('footer'); document.body.append(footer); }
    footer.classList.add('customer-service-footer');
    const info = document.createElement('div');
    info.className = 'customer-service-footer-details';
    info.innerHTML = '<strong>OneRoot Essentials</strong><p>Open every day, 6:30am - 11:00pm.</p><a href="/contact#shopping-information">Pickup, delivery &amp; payment information</a><a href="tel:0544995005">Call 0544995005</a><a href="https://wa.me/233242847065" target="_blank" rel="noopener">WhatsApp OneRoot</a>';
    footer.append(info);
    const credits = document.createElement('a');
    credits.href = '/website/photo-credits.html';
    credits.textContent = 'Product photo credits';
    info.append(credits);
  });
  render();
})();
