document.addEventListener('DOMContentLoaded', () => {
    const tableWrap = document.getElementById('compareTableWrap');
    const table = document.getElementById('compareTable');
    const empty = document.getElementById('compareEmpty');
    const clearButton = document.getElementById('clearCompare');

    function cell(text, className = '') {
        const element = document.createElement('td');
        element.textContent = text;
        element.className = `border-b border-line px-4 py-3 align-top ${className}`;
        return element;
    }

    async function loadComparison() {
        const ids = Compare.ids();
        table.replaceChildren();

        if (!ids.length) {
            empty.hidden = false;
            tableWrap.hidden = true;
            clearButton.hidden = true;
            return;
        }

        empty.hidden = true;
        tableWrap.hidden = false;
        clearButton.hidden = false;
        setLoading(true);

        try {
            const products = await Promise.all(
                ids.map(id => apiFetch(`/api/v1/products/${id}`).catch(error => {
                    if (error.status === 404) {
                        Compare.remove(id);
                        return null;
                    }
                    throw error;
                }))
            );
            const available = products.filter(Boolean);

            if (!available.length) {
                empty.hidden = false;
                tableWrap.hidden = true;
                clearButton.hidden = true;
                return;
            }

            const thead = document.createElement('thead');
            const headerRow = document.createElement('tr');
            headerRow.append(cell('Параметр', 'w-36 bg-[#EBDFE7] font-bold'));

            available.forEach(product => {
                const head = document.createElement('td');
                head.className =
                    'border-b border-line px-4 py-4 align-top';
                const link = document.createElement('a');
                link.href = `/product/${product.id}`;
                link.className = 'font-bold text-accent hover:underline';
                link.textContent = product.name;
                head.append(link);
                headerRow.append(head);
            });
            thead.append(headerRow);

            const tbody = document.createElement('tbody');
            const fields = [
                ['Зображення', product => product.image_url
                    ? {image: product.image_url, alt: product.name}
                    : 'Немає фото'],
                ['Ціна', product => `${product.final_price} грн`],
                ['Базова ціна', product => `${product.price} грн`],
                ['Знижка', product => `${product.discount_percent}%`],
                ['Категорія', product => product.category_name || 'Без категорії'],
                ['Наявність', product => Number(product.stock) > 0
                    ? `${product.stock} шт.`
                    : 'Немає в наявності'],
            ];

            fields.forEach(([label, getValue]) => {
                const row = document.createElement('tr');
                row.append(cell(label, 'w-36 bg-[#EBDFE7]/60 font-semibold'));
                available.forEach(product => {
                    const value = getValue(product);
                    if (typeof value === 'object') {
                        const imageCell = document.createElement('td');
                        imageCell.className =
                            'border-b border-line px-4 py-3 align-top';
                        const image = document.createElement('img');
                        image.src = value.image;
                        image.alt = value.alt;
                        image.loading = 'lazy';
                        image.decoding = 'async';
                        image.className =
                            'h-28 w-36 rounded-xl border border-line bg-[#EBDFE7] object-cover';
                        imageCell.append(image);
                        row.append(imageCell);
                    } else {
                        row.append(cell(String(value)));
                    }
                });
                tbody.append(row);
            });

            const removeRow = document.createElement('tr');
            removeRow.append(cell('Дія', 'w-36 bg-[#EBDFE7]/60 font-semibold'));
            available.forEach(product => {
                const actionCell = document.createElement('td');
                actionCell.className =
                    'border-b border-line px-4 py-3 align-top';
                const remove = document.createElement('button');
                remove.type = 'button';
                remove.textContent = 'Прибрати';
                remove.className =
                    'rounded-lg border border-accent/30 px-3 py-2 text-xs font-bold text-accent';
                remove.addEventListener('click', () => {
                    Compare.remove(product.id);
                    loadComparison();
                });
                actionCell.append(remove);
                removeRow.append(actionCell);
            });
            tbody.append(removeRow);

            table.append(thead, tbody);
        } catch (error) {
            showToast(error.message, 'error');
        } finally {
            setLoading(false);
        }
    }

    clearButton.addEventListener('click', () => {
        Compare.clear();
        loadComparison();
    });

    window.addEventListener('compare:changed', loadComparison);
    loadComparison();
});
