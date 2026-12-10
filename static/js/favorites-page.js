document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('favoritesProducts');
    const empty = document.getElementById('favoritesEmpty');

    async function loadFavorites() {
        const ids = Favorites.ids();
        root.replaceChildren();

        if (!ids.length) {
            empty.hidden = false;
            return;
        }

        empty.hidden = true;
        setLoading(true);

        try {
            const products = await Promise.all(
                ids.map(id => apiFetch(`/api/v1/products/${id}`).catch(error => {
                    if (error.status === 404) {
                        Favorites.remove(id);
                        return null;
                    }
                    throw error;
                }))
            );

            const available = products.filter(Boolean);
            if (!available.length) {
                empty.hidden = false;
                return;
            }

            available.forEach(product => {
                const card = document.createElement('article');
                card.className =
                    'product-card relative flex min-h-[340px] flex-col overflow-hidden rounded-2xl border border-line bg-surface p-3';

                const link = document.createElement('a');
                link.href = `/product/${product.id}`;

                if (product.image_url) {
                    const image = document.createElement('img');
                    image.src = product.image_url;
                    image.alt = product.name;
                    image.loading = 'lazy';
                    image.decoding = 'async';
                    image.className =
                        'h-52 w-full rounded-xl bg-[#EBDFE7] p-2 object-contain';
                    link.append(image);
                }

                const name = document.createElement('h2');
                name.textContent = product.name;
                name.className = 'mt-4 px-1 text-base font-bold';
                link.append(name);

                const price = document.createElement('p');
                price.textContent = `${product.final_price} грн`;
                price.className = 'mt-auto px-1 py-3 text-xl font-bold';

                const remove = document.createElement('button');
                remove.type = 'button';
                remove.textContent = 'Видалити з обраного';
                remove.className =
                    'w-full rounded-xl border border-accent/30 px-4 py-3 text-sm font-bold text-accent transition hover:bg-accent/5';
                remove.addEventListener('click', () => {
                    Favorites.remove(product.id);
                    card.remove();
                    if (!root.children.length) empty.hidden = false;
                    showToast(`«${product.name}» видалено з обраного`, 'info');
                });

                card.append(link, price, remove);
                root.append(card);
            });
        } catch (error) {
            showToast(error.message, 'error');
        } finally {
            setLoading(false);
        }
    }

    window.addEventListener('favorites:changed', loadFavorites);
    loadFavorites();
});
