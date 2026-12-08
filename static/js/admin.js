
document.addEventListener('DOMContentLoaded', () => {
    const orders = document.getElementById('orders');
    const feedback = document.getElementById('feedbackList');
    const productReviews = document.getElementById('productReviewsList');

    const filter = document.getElementById('statusFilter');
    const statistics = document.getElementById('statistics');
    const pagination = document.getElementById('ordersPagination');
    let orderPage = 1;

    function makeStatusBadge(status) {
        const badge = document.createElement('span');

        const colors = {
            'Нове': 'bg-[#C8B4C4] text-[#261F28]',
            'В обробці': 'bg-[#C8B4C4] text-[#261F28]',
            'Відправлено': 'bg-[#C8B4C4] text-[#261F28]',
            'Доставлено': 'bg-[#C8B4C4] text-[#261F28]',
            'Скасовано': 'bg-[#C8B4C4] text-[#261F28]'
        };

        badge.textContent = status;

        badge.className =
        `inline-flex rounded-full px-2.5 py-1 text-xs font-bold ${
            colors[status] || 'bg-[#C8B4C4] text-[#261F28]'
        }`;

        return badge;
    }

    function updateStatistics(orderCount, feedbackCount) {
        statistics.replaceChildren();

        [
            ['Замовлень', orderCount],
            ['Відгуків', feedbackCount]
        ].forEach(([label, count]) => {
            const card = document.createElement('div');

            card.className =
            'rounded-2xl border border-line bg-surface p-5 shadow-[var(--shadow-sm)]';

            const title = document.createElement('p');
            title.textContent = label;
            title.className = 'text-sm text-ink/55';

            const value = document.createElement('p');
            value.textContent = count;
            value.className = 'mt-2 text-3xl font-bold tracking-tight';

            card.append(title, value);
            statistics.append(card);
        });
    }

    async function loadOrders() {
        const params = new URLSearchParams({
            page: orderPage,
            per_page: 12
        });
        if (filter.value) {
            params.set('status', filter.value);
        }

        const response = await apiFetch(
            `/api/v2/orders?${params}`
        );
        const data = response.data;

        orders.replaceChildren();

        if (!data.length) {
            const row = document.createElement('tr');
            const cell = document.createElement('td');

            cell.colSpan = 6;
            cell.textContent = 'Замовлень не знайдено.';
            cell.className = 'px-4 py-10 text-center text-ink/55';

            row.append(cell);
            orders.append(row);
        }

        data.forEach(order => {
            const row = document.createElement('tr');

            row.className = 'border-b border-line last:border-0';

            const values = [
                order.id,
                order.email,
                `${order.total_price} грн`,
                null,
                order.date
            ];

            values.forEach((value, index) => {
                const cell = document.createElement('td');

                cell.className = 'px-4 py-3.5';

                if (index === 3) {
                    cell.append(makeStatusBadge(order.status));
                } else {
                    cell.textContent = value;
                }

                row.append(cell);
            });

            const actions = document.createElement('td');
            actions.className = 'px-4 py-3.5';

            const details = document.createElement('a');

            details.href = `/admin/order/${order.id}`;
            details.textContent = 'Деталі';
            details.className = 'mr-3 rounded-lg border border-line px-3 py-1.5 text-xs font-bold text-accent transition hover:bg-[#EBDFE7]';

            const remove = document.createElement('button');

            remove.textContent = 'Видалити';
            remove.className = 'rounded-lg border border-[#978090] px-3 py-1.5 text-xs font-bold text-[#261F28] transition hover:bg-[#C8B4C4]';

            remove.onclick = async () => {
                if (!confirm(
                    `Видалити замовлення №${order.id}?`
                )) return;

                try {
                    await apiFetch(
                        `/api/v1/orders/${order.id}`,
                        { method: 'DELETE' }
                    );

                    row.remove();

                    await refreshStatistics();

                    showToast(
                        'Замовлення видалено',
                        'success'
                    );

                } catch (error) {
                    if (error.status === 404) {
                        row.remove();
                        await refreshStatistics();
                    } else {
                        showToast(error.message, 'error');
                    }
                }
            };

            actions.append(details, remove);
            row.append(actions);

            orders.append(row);
        });
        renderOrdersPagination(response.meta);
    }

    function renderOrdersPagination(meta) {
        pagination.replaceChildren();

        const makeButton = (text, targetPage, disabled) => {
            const button = document.createElement('button');
            button.textContent = text;
            button.disabled = disabled;
            button.className =
                `h-10 min-w-10 rounded-xl border px-3 text-sm font-semibold ${
                    targetPage === orderPage
                        ? 'border-accent bg-accent text-[#EBDFE7]'
                        : 'border-line bg-surface text-ink/70'
                }`;
            button.onclick = () => {
                orderPage = targetPage;
                loadOrders().catch(error => renderError(orders, error, loadOrders));
            };
            return button;
        };

        pagination.append(makeButton('←', orderPage - 1, orderPage <= 1));
        for (let i = 1; i <= meta.pages; i++) {
            pagination.append(makeButton(String(i), i, i === orderPage));
        }
        pagination.append(makeButton('→', orderPage + 1, orderPage >= meta.pages));
    }

    async function loadFeedback() {
        const data = await apiFetch('/api/v1/feedback');

        feedback.replaceChildren();

        if (!data.length) {
            const empty = document.createElement('p');
            empty.textContent = 'Відгуків поки немає.';
            empty.className =
                'rounded-2xl border border-dashed border-line bg-surface/50 px-5 py-10 text-center text-sm text-ink/55 lg:col-span-2';
            feedback.append(empty);
        }

        data.forEach(item => {
            const card = document.createElement('article');

            card.className =
            'rounded-2xl border border-line bg-surface p-5 shadow-[var(--shadow-sm)]';

            const name = document.createElement('h3');

            name.textContent = item.name;
            name.className = 'font-bold';

            const email = document.createElement('p');

            email.textContent = item.email;
            email.className = 'mt-1 text-sm text-accent';

            const message = document.createElement('p');

            message.textContent = item.message;
            message.className = 'my-4 whitespace-pre-wrap leading-6 text-ink/80';

            const date = document.createElement('p');

            date.textContent = item.created_at;
            date.className = 'text-xs text-ink/60';

            const remove = document.createElement('button');

            remove.textContent = 'Видалити';
            remove.className = 'mt-4 rounded-lg border border-[#978090] px-3 py-1.5 text-xs font-bold text-[#261F28] transition hover:bg-[#C8B4C4]';

            remove.onclick = async () => {
                if (!confirm('Видалити відгук?')) return;

                try {
                    await apiFetch(
                        `/api/v1/feedback/${item.id}`,
                        { method: 'DELETE' }
                    );

                    card.remove();

                    await refreshStatistics();

                } catch (error) {
                    if (error.status === 404) {
                        card.remove();
                        await refreshStatistics();
                    } else {
                        showToast(error.message, 'error');
                    }
                }
            };

            card.append(
                name,
                email,
                message,
                date,
                remove
            );

            feedback.append(card);
        });
    }

    async function loadProductReviews() {
        if (!productReviews) return;

        const data = await apiFetch('/api/v1/product-reviews');
        productReviews.replaceChildren();

        if (!data.length) {
            const empty = document.createElement('p');
            empty.textContent = 'Відгуків товарів поки немає.';
            empty.className =
                'rounded-2xl border border-dashed border-line bg-surface/50 px-5 py-10 text-center text-sm text-ink/55 lg:col-span-2';
            productReviews.append(empty);
            return;
        }

        data.forEach(item => {
            const card = document.createElement('article');
            card.className =
                'rounded-2xl border border-line bg-surface p-5 shadow-[var(--shadow-sm)]';

            const product = document.createElement('p');
            product.textContent = item.product_name;
            product.className = 'text-sm font-bold text-accent';

            const author = document.createElement('h3');
            author.textContent = item.author_name;
            author.className = 'mt-1 font-bold';

            const rating = document.createElement('p');
            rating.textContent = '★'.repeat(item.rating) + '☆'.repeat(5 - item.rating);
            rating.className = 'mt-2 text-sm text-accent';

            const text = document.createElement('p');
            text.textContent = item.text;
            text.className = 'my-3 whitespace-pre-wrap text-sm leading-6 text-ink/80';

            const date = document.createElement('p');
            date.textContent = item.created_at;
            date.className = 'text-xs text-ink/55';

            const remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = 'Видалити відгук';
            remove.className =
                'mt-4 rounded-lg border border-[#978090] px-3 py-1.5 text-xs font-bold text-[#261F28] transition hover:bg-[#C8B4C4]';
            remove.onclick = async () => {
                if (!confirm('Видалити відгук товару?')) return;
                try {
                    await apiFetch(
                        `/api/v1/product-reviews/${item.id}`,
                        {method: 'DELETE'}
                    );
                    card.remove();
                    if (!productReviews.children.length) loadProductReviews();
                    showToast('Відгук товару видалено', 'success');
                } catch (error) {
                    showToast(error.message, 'error');
                }
            };

            card.append(product, author, rating, text, date, remove);
            productReviews.append(card);
        });
    }

    async function refreshStatistics() {
        const results = await Promise.allSettled([
            apiFetch('/api/v1/orders'),
                                                 apiFetch('/api/v1/feedback')
        ]);

        updateStatistics(
            results[0].status === 'fulfilled'
            ? results[0].value.length
            : '—',

            results[1].status === 'fulfilled'
            ? results[1].value.length
            : '—'
        );
    }

    function renderError(container, error, retry) {
        container.replaceChildren();

        const message = document.createElement('p');
        message.textContent = error.message;
        message.className = 'text-sm text-[#261F28]';

        const button = document.createElement('button');

        button.textContent = 'Повторити';
        button.className = 'ml-3 underline text-accent';

        button.onclick = retry;

        container.append(message, button);
    }

    async function initialize() {
        const results = await Promise.allSettled([
            loadOrders(),
            loadFeedback(),
            loadProductReviews()
        ]);

        if (results[0].status === 'rejected') {
            renderError(
                orders,
                results[0].reason,
                loadOrders
            );
        }

        if (results[1].status === 'rejected') {
            renderError(
                feedback,
                results[1].reason,
                loadFeedback
            );
        }

        if (results[2].status === 'rejected') {
            renderError(
                productReviews,
                results[2].reason,
                loadProductReviews
            );
        }

        await refreshStatistics();
    }

    filter.addEventListener('change', () => {
        orderPage = 1;
        loadOrders().catch(error => {
            renderError(orders, error, loadOrders);
        });
    });

    initialize();
});
