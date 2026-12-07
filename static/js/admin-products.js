
document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('adminProducts');
    const pagination = document.getElementById('adminProductsPagination');
    let page = 1;

    function renderPagination(meta) {
        pagination.replaceChildren();
        const makeButton = (text, targetPage, disabled) => {
            const button = document.createElement('button');
            button.textContent = text;
            button.disabled = disabled;
            button.className =
                `h-10 min-w-10 rounded-xl border px-3 text-sm font-semibold ${
                    targetPage === page
                        ? 'border-accent bg-accent text-[#EBDFE7]'
                        : 'border-line bg-surface text-ink/70'
                }`;
            button.onclick = () => {
                page = targetPage;
                loadProducts();
            };
            return button;
        };
        pagination.append(makeButton('←', page - 1, page <= 1));
        for (let i = 1; i <= meta.pages; i++) {
            pagination.append(makeButton(String(i), i, i === page));
        }
        pagination.append(makeButton('→', page + 1, page >= meta.pages));
    }

    async function loadProducts() {
        try {
            const response = await apiFetch(
                `/api/v2/products?page=${page}&per_page=12&include_inactive=true`
            );
            const products = response.data;

            root.replaceChildren();

            if (!products.length) {
                const empty = document.createElement('p');
                empty.textContent = 'Товарів поки немає.';
                empty.className =
                    'rounded-2xl border border-dashed border-line bg-surface/50 px-5 py-10 text-center text-sm text-ink/55 md:col-span-3';
                root.append(empty);
                return;
            }

            products.forEach(product => {
                const card = document.createElement('article');

                card.className =
                    'overflow-hidden rounded-2xl border border-line bg-surface p-3 shadow-[var(--shadow-sm)]';

                const image = document.createElement('img');

                image.src = product.image_url || '';
                image.alt = product.name;

                image.className =
                    'mb-3 h-44 w-full rounded-xl bg-[#EBDFE7] object-cover';
                if (!product.image_url) {
                    image.classList.add('hidden');
                }

                const name = document.createElement('h2');

                name.textContent = product.name;
                name.className = 'font-bold';

                const category = document.createElement('p');

                category.textContent =
                    product.category_name || 'Без категорії';
                category.className = 'mt-1 text-sm text-ink/55';

                const price = document.createElement('p');

                price.textContent =
                    `${product.final_price} грн`;
                price.className = 'mt-3 text-lg font-bold';

                const status = document.createElement('p');
                status.className = 'mt-2 text-sm font-semibold';

                const edit = document.createElement('a');

                edit.href =
                    `/admin/products/${product.id}/edit`;

                edit.textContent = 'Редагувати';

                edit.className =
                    'rounded-lg border border-accent/20 px-3 py-2 text-sm font-bold text-accent transition hover:bg-[#EBDFE7]';

                const toggleActive = document.createElement('button');
                const permanentlyDelete = document.createElement('button');

                const updateStatus = () => {
                    status.textContent = product.is_active
                        ? 'Активний'
                        : 'Неактивний';
                    status.className = product.is_active
                        ? 'mt-2 text-sm font-semibold text-[#261F28]'
                        : 'mt-2 text-sm font-semibold text-ink/50';
                    toggleActive.textContent = product.is_active
                        ? 'Деактивувати'
                        : 'Відновити';
                    toggleActive.className = product.is_active
                        ? 'rounded-lg border border-[#978090] px-3 py-2 text-sm font-bold text-[#261F28] transition hover:bg-[#C8B4C4]'
                        : 'rounded-lg border border-[#978090] px-3 py-2 text-sm font-bold text-[#261F28] transition hover:bg-[#C8B4C4]';
                    permanentlyDelete.hidden = Boolean(product.is_active);
                };
                updateStatus();

                toggleActive.onclick = async () => {
                    const activating = !product.is_active;
                    if (
                        !activating
                        && !confirm('Приховати товар із каталогу?')
                    ) return;

                    try {
                        if (activating) {
                            await apiFetch(
                                `/api/v1/products/${product.id}`,
                                {
                                    method: 'PATCH',
                                    body: { is_active: true }
                                }
                            );
                        } else {
                            await apiFetch(
                                `/api/v1/products/${product.id}`,
                                { method: 'DELETE' }
                            );
                        }

                        product.is_active = activating ? 1 : 0;
                        updateStatus();
                        showToast(
                            activating ? 'Товар відновлено' : 'Товар приховано',
                            'success'
                        );
                    } catch (error) {
                        showToast(error.message, 'error');
                    }
                };

                permanentlyDelete.textContent = 'Видалити назавжди';
                permanentlyDelete.className =
                    'rounded-lg border border-[#978090] px-3 py-2 text-sm font-bold text-[#261F28] transition hover:bg-[#C8B4C4]';
                permanentlyDelete.onclick = async () => {
                    if (
                        !confirm(
                            'Видалити товар назавжди? Цю дію неможливо скасувати.'
                        )
                    ) return;

                    try {
                        await apiFetch(
                            `/api/v1/products/${product.id}/permanent`,
                            { method: 'DELETE' }
                        );

                        card.remove();
                        if (!root.children.length) {
                            const empty = document.createElement('p');
                            empty.textContent = 'Товарів поки немає.';
                            empty.className =
                                'rounded-2xl border border-dashed border-line bg-surface/50 px-5 py-10 text-center text-sm text-ink/55 md:col-span-3';
                            root.append(empty);
                        }
                        showToast('Товар видалено назавжди', 'success');
                    } catch (error) {
                        showToast(error.message, 'error');
                    }
                };

                const actions = document.createElement('div');
                actions.className = 'mt-4 flex flex-wrap gap-2';
                actions.append(edit, toggleActive, permanentlyDelete);
                card.append(image, name, category, price, status, actions);

                root.append(card);
            });
            renderPagination(response.meta);

        } catch (error) {
            root.replaceChildren();

            const message = document.createElement('p');
            message.textContent = error.message;

            const retry = document.createElement('button');
            retry.textContent = 'Повторити';
            retry.onclick = loadProducts;

            root.append(message, retry);
        }
    }

    loadProducts();
});
