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
    const params = new URLSearchParams(location.search);
    const cold = location.pathname === '/cold-store' || params.get('frozen') === '1';
    const deals = !cold && params.get('offers') === '1';
    mount.innerHTML = `<div class="customer-utility"><span>Everyday value, close to home <span class="customer-location"> / Amasaman, Medie</span></span><nav aria-label="Customer and portal links"><a href="/vacancies">Careers</a><details><summary>Staff portal</summary><div><a href="/operations/">Open Staff App</a><a href="/tenant/login">Tenant portal</a></div></details></nav></div>
      <header class="customer-header"><a class="customer-brand" href="/"><img src="/assets/oneroot-icon-transparent.png" alt="OneRoot Essentials mark"><span><strong>OneRoot Essentials</strong><small>Daily essentials. Local service.</small></span></a><form class="customer-search" action="/shop" method="get" role="search"><label class="customer-sr-only" for="customerSearch">Search OneRoot products</label><input id="customerSearch" name="q" type="search" placeholder="Search groceries, products and essentials"><button type="submit">Search</button></form><div class="customer-actions"><button type="button" class="customer-menu-toggle" aria-controls="customerNavigation" aria-expanded="false">Menu</button><span data-customer-basket></span></div><nav id="customerNavigation" class="customer-nav" aria-label="Primary">${links.map(([href, label]) => {
        const target = href.split('#')[0].split('?')[0];
        const active = href.includes('offers=1') ? deals : target === '/cold-store' ? cold : target === location.pathname && !deals && !cold;
        return `<a href="${href}"${label === 'Offers & Deals' ? ' class="customer-offer"' : ''}${active ? ' aria-current="page"' : ''}>${label.replace(/&/g, '&amp;')}</a>`;
      }).join('')}</nav></header>`;
    mount.querySelector('input').value = params.get('q') || '';
    const basketMount = mount.querySelector('[data-customer-basket]');
    if (basket) basketMount.append(basket);
    else basketMount.innerHTML = '<a class="customer-shop" href="/shop#shop">Shop Now</a>';
    mount.querySelector('.customer-menu-toggle').addEventListener('click', event => {
      const open = event.currentTarget.getAttribute('aria-expanded') !== 'true';
      event.currentTarget.setAttribute('aria-expanded', String(open));
      mount.classList.toggle('customer-menu-open', open);
    });
  }
  window.OneRootCustomerHeader = {render};
  render();
})();
