
document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('filterForm');
    const products = document.getElementById('products');
    const pagination = document.getElementById('pagination');

    let page = 1;
    let perPage = 12;
    let requestNumber = 0;
    let searchTimer;
    let suggestionTimer;
    let suggestionIndex = -1;

    function restoreFiltersFromUrl() {
        const params = new URLSearchParams(window.location.search);
        const requestedPage = Number(params.get('page'));
        const requestedPerPage = Number(params.get('per_page'));
        const sortValues = Array.from(form.elements.sort.options)
            .map(option => option.value);

        page = Number.isInteger(requestedPage) && requestedPage > 0
            ? requestedPage
            : 1;
        perPage = [12, 24, 48].includes(requestedPerPage)
            ? requestedPerPage
            : 12;

        form.elements.q.value = params.get('q') || '';
        form.elements.category.value =
            params.get('category_id') || params.get('category') || '';
        form.elements.min_price.value = params.get('min_price') || '';
        form.elements.max_price.value = params.get('max_price') || '';
        form.elements.sort.value = sortValues.includes(params.get('sort'))
            ? params.get('sort')
            : 'id';
        form.elements.per_page.value = String(perPage);
        form.elements.on_sale.checked =
            ['1', 'true'].includes((params.get('on_sale') || '').toLowerCase());
    }

    async function loadCategories() {
        const response = await apiFetch(
            '/api/v2/categories'
        );

        const select = form.elements.category;

        response.data.forEach(category => {
            select.add(
                new Option(
                    '— '.repeat(category.level) + category.name,
                    category.id
                )
            );
        });
    }

    const searchSuggestions = document.getElementById('searchSuggestions');
    const searchInput = form.elements.q;

    function hideSuggestions() {
        searchSuggestions.hidden = true;
        searchInput.setAttribute('aria-expanded', 'false');
        suggestionIndex = -1;
        searchInput.closest('#searchField')?.classList.remove('is-open');
    }

    function selectSuggestion(index) {
        const items = Array.from(
            searchSuggestions.querySelectorAll('[role="option"]')
        );
        if (!items.length) return;
        suggestionIndex = Math.max(
            0,
            Math.min(index, items.length - 1)
        );
        items.forEach((item, itemIndex) => {
            item.classList.toggle('bg-base', itemIndex === suggestionIndex);
            item.setAttribute('aria-selected', String(itemIndex === suggestionIndex));
        });
        items[suggestionIndex].scrollIntoView({block: 'nearest'});
    }

    async function loadSuggestions() {
        const query = searchInput.value.trim();
        if (query.length < 2) {
            hideSuggestions();
            return;
        }

        try {
            const suggestions = await apiFetch(
                `/api/v1/products/suggestions?q=${encodeURIComponent(query)}`
            );
            searchSuggestions.replaceChildren();
            suggestionIndex = -1;

            if (!suggestions.length) {
                hideSuggestions();
                return;
            }

            suggestions.forEach(product => {
                const link = document.createElement('a');
                link.href = `/product/${product.id}`;
                link.setAttribute('role', 'option');
                link.setAttribute('aria-selected', 'false');
                link.className =
                    'flex items-center gap-3 rounded-lg px-2.5 py-2 transition hover:bg-base';

                if (product.image_url) {
                    const image = document.createElement('img');
                    image.src = product.image_url;
                    image.alt = '';
                    image.loading = 'lazy';
                    image.decoding = 'async';
                    image.className =
                        'h-11 w-11 shrink-0 rounded-lg border border-line object-cover';
                    link.append(image);
                }

                const text = document.createElement('span');
                text.className = 'min-w-0 flex-1';
                const name = document.createElement('span');
                name.textContent = product.name;
                name.className = 'block truncate text-sm font-semibold';
                const price = document.createElement('span');
                price.textContent = `${product.final_price} грн`;
                price.className = 'mt-0.5 block text-xs text-ink/55';
                text.append(name, price);
                link.append(text);
                searchSuggestions.append(link);
            });

            searchSuggestions.hidden = false;
            searchInput.setAttribute('aria-expanded', 'true');
            searchInput.closest('#searchField')?.classList.add('is-open');
        } catch {
            hideSuggestions();
        }
    }

    function createProductCard(product) {
        const card = document.createElement('article');

        card.className =
            'product-card group flex min-h-[390px] flex-col overflow-hidden rounded-2xl border border-line bg-surface p-3';

        const image = document.createElement('img');

        image.src = product.image_url || '';
        image.alt = product.name;
        image.loading = 'lazy';
        image.decoding = 'async';

        image.className =
            'h-52 w-full rounded-xl bg-[#EBDFE7] p-2 object-contain';

        if (!product.image_url) {
            image.classList.add('hidden');
        }

        const detailLink = document.createElement('a');
        detailLink.href = `/product/${product.id}`;
        detailLink.className = 'block';
        detailLink.append(image);

        const name = document.createElement('h2');
        name.textContent = product.name;
        name.className = 'mt-4 px-1 text-base font-bold leading-6';
        const nameLink = document.createElement('a');
        nameLink.href = `/product/${product.id}`;
        nameLink.className = 'hover:text-accent';
        nameLink.append(name);

        const category = document.createElement('p');
        category.textContent =
            product.category_name || 'Без категорії';

        category.className = 'mt-1 px-1 text-xs text-ink/50';

        card.append(detailLink);

        const favoriteButton = document.createElement('button');
        favoriteButton.type = 'button';
        favoriteButton.className =
            'absolute right-4 top-4 z-10 flex h-10 w-10 items-center justify-center rounded-full border border-line bg-surface text-xl text-accent shadow-[var(--shadow-sm)] transition hover:scale-105';

        function updateFavoriteButton() {
            const isFavorite = Favorites.has(product.id);
            favoriteButton.textContent = isFavorite ? '♥' : '♡';
            favoriteButton.setAttribute(
                'aria-label',
                isFavorite ? 'Видалити з обраного' : 'Додати в обране'
            );
            favoriteButton.setAttribute('aria-pressed', String(isFavorite));
        }

        favoriteButton.addEventListener('click', () => {
            const isFavorite = Favorites.toggle(product.id);
            updateFavoriteButton();
            showToast(
                isFavorite
                    ? `«${product.name}» додано в обране`
                    : `«${product.name}» видалено з обраного`,
                isFavorite ? 'success' : 'info'
            );
        });

        updateFavoriteButton();
        card.append(favoriteButton);

        const compareButton = document.createElement('button');
        compareButton.type = 'button';
        compareButton.className =
            'mt-1 w-full rounded-xl border border-accent/30 px-4 py-3 text-sm font-bold text-accent transition hover:bg-accent/5';

        function updateCompareButton() {
            const selected = Compare.has(product.id);
            compareButton.textContent = selected
                ? 'Прибрати з порівняння'
                : 'Додати до порівняння';
            compareButton.setAttribute('aria-pressed', String(selected));
        }

        compareButton.addEventListener('click', () => {
            const selected = Compare.toggle(product.id);
            if (selected === null) {
                showToast(
                    `Можна порівнювати не більше ${Compare.maxItems} товарів`,
                    'error'
                );
                return;
            }
            updateCompareButton();
            showToast(
                selected
                    ? `«${product.name}» додано до порівняння`
                    : `«${product.name}» прибрано з порівняння`,
                selected ? 'success' : 'info'
            );
        });

        updateCompareButton();

        const discountWrap = document.createElement('div');
        discountWrap.className = 'mt-3 flex min-h-7 items-center px-1';

        if (Number(product.discount_percent) > 0) {
            const oldPrice = document.createElement('p');

            oldPrice.textContent =
                `${product.price} грн`;

            oldPrice.className =
                'mr-2 text-sm text-ink/40 line-through';

            const discount = document.createElement('span');

            discount.textContent =
                `-${product.discount_percent}%`;

            discount.className =
                'rounded-md bg-accent px-2 py-1 text-[11px] font-bold text-[#EBDFE7]';

            discountWrap.append(oldPrice, discount);
        }

        card.append(nameLink, category, discountWrap);

        if (Number(product.stock) <= 0) {
            const availability = document.createElement('p');
            availability.textContent = 'Немає в наявності';
            availability.className = 'mt-2 px-1 text-sm font-semibold text-[#261F28]';
            card.append(availability);
        }

        const price = document.createElement('p');

        price.textContent =
            `${product.final_price} грн`;

        price.className = 'mt-auto px-1 pb-3 text-xl font-bold';

        const button = document.createElement('button');

        button.type = 'button';
        const inStock = Number(product.stock) > 0;
        button.textContent = inStock ? 'В кошик' : 'Немає в наявності';
        button.disabled = !inStock;

        button.className =
            'mt-1 w-full rounded-xl bg-accent px-4 py-3 text-sm font-bold text-[#EBDFE7] shadow-[0_6px_16px_rgba(92,75,87,.12)] hover:bg-[#5C4B57] disabled:cursor-not-allowed disabled:opacity-50';

        button.addEventListener('click', () => {
            if (!inStock) return;
            Cart.add(product.id);

            showToast(
                `«${product.name}» додано до кошика`,
                'success'
            );
        });

        const detailButton = document.createElement('a');
        detailButton.href = `/product/${product.id}`;
        detailButton.textContent = 'Детальніше';
        detailButton.className =
            'mt-1 block w-full rounded-xl border border-accent/30 px-4 py-3 text-center text-sm font-bold text-accent transition hover:bg-accent/5';

        card.append(price, detailButton, compareButton, button);

        return card;
    }

    function renderPagination(meta) {
        pagination.replaceChildren();

        pagination.className =
            'mt-8 flex flex-wrap items-center justify-center gap-2';

        const previous = document.createElement('button');
        previous.textContent = '←';
        previous.disabled = page <= 1;
        previous.className =
            'h-10 min-w-10 rounded-xl border border-line bg-surface px-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-40';

        previous.onclick = () => {
            page--;
            loadProducts();
        };

        pagination.append(previous);

        for (let i = 1; i <= meta.pages; i++) {
            const button = document.createElement('button');

            button.textContent = i;
            button.disabled = i === page;

            button.className =
                `h-10 min-w-10 rounded-xl border px-3 text-sm font-semibold transition ${
                    i === page
                        ? 'border-accent bg-accent text-[#EBDFE7]'
                        : 'border-line bg-surface text-ink/70 hover:border-accent/30 hover:text-accent'
                }`;

            button.onclick = () => {
                page = i;
                loadProducts();
            };

            pagination.append(button);
        }

        const next = document.createElement('button');

        next.textContent = '→';
        next.disabled = page >= meta.pages;
        next.className =
            'h-10 min-w-10 rounded-xl border border-line bg-surface px-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-40';

        next.onclick = () => {
            page++;
            loadProducts();
        };

        pagination.append(next);
    }

    async function loadProducts() {
        const currentRequest = ++requestNumber;
        perPage = Number(form.elements.per_page.value) || 12;

        const min = form.elements.min_price.value;
        const max = form.elements.max_price.value;

        if (min && max && Number(min) > Number(max)) {
            showToast(
                'Мінімальна ціна більша за максимальну.',
                'error'
            );
            return;
        }

        const params = new URLSearchParams();

        params.set('page', page);
        params.set('per_page', perPage);

        const fields = [
            ['q', 'q'],
            ['category', 'category_id'],
            ['min_price', 'min_price'],
            ['max_price', 'max_price'],
            ['sort', 'sort']
        ];

        fields.forEach(([field, parameter]) => {
            const value = form.elements[field].value;

            if (value) {
                params.set(parameter, value);
            }
        });

        if (form.elements.on_sale.checked) {
            params.set('on_sale', 'true');
        }

        const url = new URL(window.location.href);
        url.search = params.toString();
        window.history.replaceState({}, '', url);

        try {
            setLoading(true);

            const response = await apiFetch(
                `/api/v2/products?${params}`
            );

            if (currentRequest !== requestNumber) return;

            products.replaceChildren();

            if (page > response.meta.pages && response.meta.pages > 0) {
                page = response.meta.pages;
                loadProducts();
                return;
            }

            if (!response.data.length) {
                products.textContent = 'Товарів не знайдено.';
            }

            response.data.forEach(product => {
                products.append(
                    createProductCard(product)
                );
            });

            renderPagination(response.meta);

        } catch (error) {
            products.replaceChildren();

            const message = document.createElement('p');
            message.textContent = error.message;

            const retry = document.createElement('button');
            retry.textContent = 'Повторити';
            retry.onclick = loadProducts;

            products.append(message, retry);

        } finally {
            setLoading(false);
        }
    }

    form.addEventListener('input', event => {
        page = 1;

        if (event.target.name === 'q') {
            clearTimeout(searchTimer);
            clearTimeout(suggestionTimer);

            searchTimer = setTimeout(
                loadProducts,
                400
            );
            suggestionTimer = setTimeout(
                loadSuggestions,
                180
            );
        } else {
            loadProducts();
        }
    });

    searchInput.addEventListener('keydown', event => {
        const options = Array.from(
            searchSuggestions.querySelectorAll('[role="option"]')
        );
        if (event.key === 'ArrowDown' && options.length) {
            event.preventDefault();
            selectSuggestion(
                suggestionIndex < options.length - 1
                    ? suggestionIndex + 1
                    : 0
            );
        } else if (event.key === 'ArrowUp' && options.length) {
            event.preventDefault();
            selectSuggestion(
                suggestionIndex > 0
                    ? suggestionIndex - 1
                    : options.length - 1
            );
        } else if (event.key === 'Enter' && suggestionIndex >= 0) {
            event.preventDefault();
            options[suggestionIndex].click();
        } else if (event.key === 'Escape') {
            hideSuggestions();
        }
    });

    document.addEventListener('pointerdown', event => {
        if (!searchSuggestions.contains(event.target) &&
            !searchInput.contains(event.target)) {
            hideSuggestions();
        }
    });

    form.addEventListener('change', () => {
        page = 1;
        loadProducts();
    });

    form.addEventListener('reset', () => {
        setTimeout(() => {
            page = 1;
            loadProducts();
        }, 0);
    });

    window.addEventListener('popstate', () => {
        restoreFiltersFromUrl();
        loadProducts();
    });

    loadCategories()
        .then(() => {
            restoreFiltersFromUrl();
            return loadProducts();
        })
        .catch(error => showToast(error.message, 'error'));
});
