
document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('productForm');

    const id = form.dataset.productId;

    const category = form.elements.category_id;
    const preview = document.getElementById('imagePreview');
    const previewPlaceholder = document.getElementById('imagePreviewPlaceholder');
    const imageInput = form.elements.image;
    const fileInput = form.elements.image_file;
    const errors = document.getElementById('formErrors');
    let existingImageUrl = '';
    let previewObjectUrl = '';
    let pendingPreviewUrls = [];
    const mediaGallery = document.getElementById('productMediaGallery');
    const pendingMediaPreview = document.getElementById('pendingMediaPreview');
    const mediaDropZone = document.getElementById('mediaDropZone');
    let selectedMediaFiles = [];

    async function compressMediaFile(file) {
        if (file.type === 'image/gif') return file;

        const objectUrl = URL.createObjectURL(file);
        try {
            const image = await new Promise((resolve, reject) => {
                const element = new Image();
                element.onload = () => resolve(element);
                element.onerror = reject;
                element.src = objectUrl;
            });

            const maxSide = 1600;
            const scale = Math.min(
                1,
                maxSide / Math.max(image.naturalWidth, image.naturalHeight)
            );
            const width = Math.max(1, Math.round(image.naturalWidth * scale));
            const height = Math.max(1, Math.round(image.naturalHeight * scale));
            const canvas = document.createElement('canvas');
            canvas.width = width;
            canvas.height = height;
            const context = canvas.getContext('2d');
            context.drawImage(image, 0, 0, width, height);

            const outputType = file.type === 'image/png'
                ? 'image/webp'
                : file.type;
            const blob = await new Promise(resolve =>
                canvas.toBlob(resolve, outputType, 0.82)
            );
            if (!blob) return file;

            const extension = outputType === 'image/png'
                ? 'png'
                : outputType === 'image/webp'
                    ? 'webp'
                    : 'jpg';
            return new File(
                [blob],
                file.name.replace(/\.[^.]+$/, `.${extension}`),
                {type: outputType, lastModified: Date.now()}
            );
        } finally {
            URL.revokeObjectURL(objectUrl);
        }
    }

    async function compressSelectedMediaFiles() {
        const compressed = [];
        for (const file of selectedMediaFiles) {
            try {
                compressed.push(await compressMediaFile(file));
            } catch {
                compressed.push(file);
            }
        }
        selectedMediaFiles = compressed;
    }

    async function loadMediaGallery() {
        if (!mediaGallery || !id) return;
        const media = await apiFetch(`/api/v1/products/${id}/media`);
        mediaGallery.replaceChildren();

        if (!media.length) {
            const empty = document.createElement('p');
            empty.textContent = 'Фото у галереї ще немає.';
            empty.className =
                'col-span-full rounded-xl border border-dashed border-line px-4 py-8 text-center text-sm text-ink/55';
            mediaGallery.append(empty);
            return;
        }

        media.forEach(item => {
            const card = document.createElement('article');
            card.className =
                'overflow-hidden rounded-xl border border-line bg-surface p-2';

            const image = document.createElement('img');
            image.src = item.url;
            image.alt = 'Фото товару';
            image.loading = 'lazy';
            image.className =
                'aspect-[4/3] w-full rounded-lg bg-[#EBDFE7] object-cover';

            const badge = document.createElement('p');
            badge.textContent = item.is_primary ? 'Головне фото' : '';
            badge.className =
                'mt-2 min-h-5 text-center text-xs font-bold text-accent';

            const actions = document.createElement('div');
            actions.className = 'mt-2 flex gap-2';

            if (!item.is_primary) {
                const primary = document.createElement('button');
                primary.type = 'button';
                primary.textContent = 'Головним';
                primary.className =
                    'flex-1 rounded-lg border border-accent/30 px-2 py-2 text-xs font-bold text-accent';
                primary.onclick = async () => {
                    await apiFetch(
                        `/api/v1/product-media/${item.id}/primary`,
                        {method: 'PATCH'}
                    );
                    await loadMediaGallery();
                    showToast('Головне фото оновлено', 'success');
                };
                actions.append(primary);
            }

            const remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = 'Видалити';
            remove.className =
                'flex-1 rounded-lg border border-[#978090] px-2 py-2 text-xs font-bold text-[#261F28]';
            remove.onclick = async () => {
                if (!confirm('Видалити фото з галереї?')) return;
                await apiFetch(
                    `/api/v1/product-media/${item.id}`,
                    {method: 'DELETE'}
                );
                await loadMediaGallery();
                showToast('Фото видалено', 'success');
            };
            actions.append(remove);

            card.append(image, badge, actions);
            mediaGallery.append(card);
        });
    }

    function showPreview(source) {
        if (previewObjectUrl) {
            URL.revokeObjectURL(previewObjectUrl);
            previewObjectUrl = '';
        }

        preview.hidden = true;
        preview.removeAttribute('src');

        if (!source) {
            previewPlaceholder.textContent = 'Зображення з’явиться тут';
            previewPlaceholder.hidden = false;
            return;
        }

        previewPlaceholder.textContent = 'Завантаження зображення…';
        previewPlaceholder.hidden = false;

        preview.onload = () => {
            preview.hidden = false;
            previewPlaceholder.hidden = true;
        };

        preview.onerror = () => {
            preview.hidden = true;
            previewPlaceholder.textContent =
                'Не вдалося завантажити зображення. Перевірте файл або URL.';
            previewPlaceholder.hidden = false;
        };

        preview.src = source;
    }

    function updatePreview() {
        const files = selectedMediaFiles.length
            ? selectedMediaFiles
            : Array.from(fileInput.files);

        pendingPreviewUrls.forEach(url => URL.revokeObjectURL(url));
        pendingPreviewUrls = [];
        if (pendingMediaPreview) pendingMediaPreview.replaceChildren();

        if (files.length) {
            const invalidFile = files.find(file =>
                file.size > 5 * 1024 * 1024 ||
                !['image/jpeg', 'image/png', 'image/gif', 'image/webp'].includes(file.type)
            );
            if (invalidFile) {
                showPreview('');
                previewPlaceholder.textContent =
                    'Виберіть JPG, PNG, GIF або WEBP до 5 МБ.';
                return;
            }

            files.forEach((file, index) => {
                const objectUrl = URL.createObjectURL(file);
                pendingPreviewUrls.push(objectUrl);

                if (index === 0) {
                    showPreview(objectUrl);
                    previewObjectUrl = objectUrl;
                }

                if (pendingMediaPreview) {
                    const card = document.createElement('div');
                    card.className =
                        'relative aspect-[4/3] overflow-hidden rounded-lg border border-line bg-[#EBDFE7]';
                    const image = document.createElement('img');
                    image.src = objectUrl;
                    image.alt = `Попередній перегляд ${index + 1}`;
                    image.className = 'h-full w-full object-cover';
                    card.append(image);
                    pendingMediaPreview.append(card);
                }
            });
            return;
        }

        showPreview(imageInput.value.trim() || existingImageUrl);
    }

    async function initialize() {
        const response = await apiFetch(
            '/api/v2/categories'
        );

        response.data.forEach(item => {
            category.add(
                new Option(
                    '— '.repeat(item.level) + item.name,
                    item.id
                )
            );
        });

        if (!id) return;

        const product = await apiFetch(
            `/api/v1/products/${id}`
        );

        form.elements.name.value = product.name;
        form.elements.price.value = product.price;

        form.elements.discount_percent.value =
            product.discount_percent;

        form.elements.stock.value = product.stock;

        form.elements.image.value = product.image || '';
        existingImageUrl = product.image_url || '';

        category.value = product.category_id || '';

        updatePreview();
        await loadMediaGallery();
    }

    imageInput.addEventListener('input', updatePreview);
    fileInput.addEventListener('change', updatePreview);

    function setSelectedMediaFiles(files) {
        const allowed = [
            'image/jpeg',
            'image/png',
            'image/gif',
            'image/webp'
        ];
        const valid = Array.from(files).filter(file =>
            allowed.includes(file.type) &&
            file.size <= 5 * 1024 * 1024
        );

        if (valid.length !== Array.from(files).length) {
            errors.textContent =
                'Дозволені JPG, PNG, GIF, WEBP до 5 МБ кожне.';
        } else {
            errors.textContent = '';
        }

        selectedMediaFiles = valid;
        updatePreview();
    }

    if (mediaDropZone) {
        mediaDropZone.addEventListener('click', () => fileInput.click());
        mediaDropZone.addEventListener('keydown', event => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                fileInput.click();
            }
        });
        mediaDropZone.addEventListener('dragenter', event => {
            event.preventDefault();
            mediaDropZone.classList.add('border-accent', 'bg-[#C8B4C4]/30');
        });
        mediaDropZone.addEventListener('dragover', event => {
            event.preventDefault();
        });
        mediaDropZone.addEventListener('dragleave', () => {
            mediaDropZone.classList.remove('border-accent', 'bg-[#C8B4C4]/30');
        });
        mediaDropZone.addEventListener('drop', event => {
            event.preventDefault();
            mediaDropZone.classList.remove('border-accent', 'bg-[#C8B4C4]/30');
            setSelectedMediaFiles(event.dataTransfer.files);
        });
    }

    fileInput.addEventListener('change', () => {
        selectedMediaFiles = Array.from(fileInput.files);
        updatePreview();
    });

    form.addEventListener('submit', async event => {
        event.preventDefault();

        errors.textContent = '';

        const fields = form.elements;

        const name = fields.name.value.trim();
        const price = Number(fields.price.value);
        const discount = Number(
            fields.discount_percent.value || 0
        );
        const stock = Number(fields.stock.value);

        const image = fields.image.value.trim();
        const mediaFiles = selectedMediaFiles.length
            ? selectedMediaFiles
            : Array.from(fields.image_file.files);

        if (!name || name.length > 100) {
            errors.textContent = 'Назва має містити до 100 символів.';
            return;
        }

        if (!Number.isFinite(price) || price < 0) {
            errors.textContent = 'Некоректна ціна.';
            return;
        }

        if (discount < 0 || discount > 100) {
            errors.textContent = 'Знижка має бути від 0 до 100%.';
            return;
        }

        if (!Number.isInteger(stock) || stock < 0) {
            errors.textContent = 'Залишок має бути цілим невід’ємним числом.';
            return;
        }

        if (image.length > 500) {
            errors.textContent = 'URL надто довгий.';
            return;
        }

        if (mediaFiles.length) {
            const allowed = [
                'image/jpeg',
                'image/png',
                'image/gif',
                'image/webp'
            ];

            const invalidFile = mediaFiles.find(
                item => !allowed.includes(item.type) ||
                    item.size > 5 * 1024 * 1024
            );
            if (invalidFile) {
                errors.textContent =
                    'Дозволені JPG, PNG, GIF, WEBP до 5 МБ.';

                return;
            }
        }

        const body = {
            name,
            price,
            image,
            discount_percent: discount,
            stock,
            category_id: category.value
                ? Number(category.value)
                : null
        };

        const button = form.querySelector('[type="submit"]');

        button.disabled = true;

        try {
            const product = await apiFetch(
                id
                    ? `/api/v1/products/${id}`
                    : '/api/v1/products',
                {
                    method: id ? 'PUT' : 'POST',
                    body
                }
            );

            if (mediaFiles.length) {
                await compressSelectedMediaFiles();
                for (const mediaFile of selectedMediaFiles) {
                    const formData = new FormData();
                    formData.append('image_file', mediaFile);
                    await apiFetch(
                        `/api/v1/products/${product.id}/media`,
                        {
                            method: 'POST',
                            body: formData
                        }
                    );
                }
            }

            flashNext('Товар успішно збережено');

            location.href = '/admin/products';

        } catch (error) {
            errors.textContent = error.message;

        } finally {
            button.disabled = false;
        }
    });

    initialize().catch(error => {
        if (error.status === 404) {
            errors.textContent = 'Товар не знайдено.';
        } else {
            errors.textContent = error.message;
        }
    });
});
