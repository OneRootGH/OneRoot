(() => {
  const mount = document.querySelector('[data-customer-header]');
  if (!mount) return;
  const links = [
    ['/shop', 'All Products'], ['/shop?offers=1#shop', 'On Offer'],
    ['/food#shop', 'Order Food'], ['/shop?area=cold-store-groceries&frozen=1#shop', 'Cold Store'],
    ['/laundry#book', 'Laundry'], ['/equipment#book', 'Equipment'],
    ['/apartments', 'Apartments'], ['/home-maintenance', 'Repairs & Artisans'],
    ['/wholesale', 'Wholesale']
  ];
  mount.innerHTML = `<div class="customer-utility"><span>OneRoot Essentials <span class="customer-location"> / Amasaman, Medie</span></span><nav aria-label="Customer and portal links"><a href="/track-order">Track order</a><a href="/vacancies">Careers</a><details><summary>Staff portal</summary><div><a href="/operations/">Open Staff App</a><a href="/tenant/login">Tenant portal</a></div></details><a href="/contact">Contact</a></nav></div>
    <header class="customer-header"><a class="customer-brand" href="/"><img src="/assets/oneroot-icon-transparent.png" alt="OneRoot Essentials mark"><span><strong>OneRoot Essentials</strong><small>Shop Daily Essentials</small></span></a><form class="customer-search" action="/shop" method="get" role="search"><label class="customer-sr-only" for="customerSearch">Search OneRoot products</label><input id="customerSearch" name="q" type="search" placeholder="What are you looking for?"><button type="submit">Search</button></form><a class="customer-shop" href="/shop#shop">Browse products</a><nav class="customer-nav" aria-label="Primary">${links.map(([href,label]) => `<a href="${href}"${label === 'On Offer' ? ' class="customer-offer"' : ''}${href.split('#')[0] === location.pathname ? ' aria-current="page"' : ''}>${label}</a>`).join('')}</nav></header>`;
})();
