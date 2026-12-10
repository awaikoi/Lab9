document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('addToCart');
    const favoriteButton = document.getElementById('favoriteToggle');

    button.addEventListener('click', () => {
        Cart.add(Number(button.dataset.productId));
        showToast(`«${button.dataset.productName}» додано до кошика`, 'success');
    });

    if (favoriteButton) {
        const productId = Number(favoriteButton.dataset.productId);
        const productName = favoriteButton.dataset.productName;
        const icon = favoriteButton.querySelector('[data-favorite-icon]');
        const label = favoriteButton.querySelector('[data-favorite-label]');

        function updateFavoriteButton() {
            const isFavorite = Favorites.has(productId);
            icon.textContent = isFavorite ? '♥' : '♡';
            label.textContent = isFavorite ? 'В обраному' : 'В обране';
            favoriteButton.setAttribute('aria-pressed', String(isFavorite));
        }

        favoriteButton.addEventListener('click', () => {
            const isFavorite = Favorites.toggle(productId);
            updateFavoriteButton();
            showToast(
                isFavorite
                    ? `«${productName}» додано в обране`
                    : `«${productName}» видалено з обраного`,
                isFavorite ? 'success' : 'info'
            );
        });

        updateFavoriteButton();
    }

    const compareButton = document.getElementById('compareToggle');
    if (compareButton) {
        const productId = Number(compareButton.dataset.productId);
        const productName = compareButton.dataset.productName;
        const label = compareButton.querySelector('[data-compare-label]');

        function updateCompareButton() {
            const selected = Compare.has(productId);
            label.textContent = selected
                ? 'У порівнянні'
                : 'Порівняти';
            compareButton.setAttribute('aria-pressed', String(selected));
        }

        compareButton.addEventListener('click', () => {
            const selected = Compare.toggle(productId);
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
                    ? `«${productName}» додано до порівняння`
                    : `«${productName}» прибрано з порівняння`,
                selected ? 'success' : 'info'
            );
        });

        updateCompareButton();
    }

    const productId = Number(document.getElementById('addToCart')?.dataset.productId);
    const reviewsContainer = document.getElementById('productReviews');
    const ratingSummary = document.getElementById('reviewRatingSummary');
    const reviewForm = document.getElementById('reviewForm');
    const reviewHint = document.getElementById('reviewFormHint');
    const reviewError = document.getElementById('reviewError');
    const starsContainer = document.getElementById('reviewStars');
    const productPrimaryImage = document.getElementById('productPrimaryImage');
    const productMediaGallery = document.getElementById('productMediaGallery');
    const productMediaPrev = document.getElementById('productMediaPrev');
    const productMediaNext = document.getElementById('productMediaNext');
    const productLightbox = document.getElementById('productLightbox');
    const productLightboxImage = document.getElementById('productLightboxImage');
    const productLightboxClose = document.getElementById('productLightboxClose');
    const productLightboxPrev = document.getElementById('productLightboxPrev');
    const productLightboxNext = document.getElementById('productLightboxNext');
    let productMediaItems = [];
    let productMediaIndex = 0;

    function openProductLightbox() {
        if (!productMediaItems.length || !productLightbox) return;
        productLightboxImage.src = productMediaItems[productMediaIndex].url;
        productLightbox.hidden = false;
        document.body.classList.add('overflow-hidden');
        productLightboxClose?.focus();
    }

    function closeProductLightbox() {
        if (!productLightbox) return;
        productLightbox.hidden = true;
        document.body.classList.remove('overflow-hidden');
    }

    function showProductMedia(index) {
        if (!productMediaItems.length) return;
        productMediaIndex =
            (index + productMediaItems.length) % productMediaItems.length;
        const item = productMediaItems[productMediaIndex];

        if (productPrimaryImage) {
            productPrimaryImage.classList.remove('product-image-visible');
            productPrimaryImage.classList.add('product-image-changing');
            window.setTimeout(() => {
                productPrimaryImage.src = item.url;
                productPrimaryImage.onload = () => {
                    productPrimaryImage.classList.remove('product-image-changing');
                    productPrimaryImage.classList.add('product-image-visible');
                };
            }, 120);
        }

        if (!productLightbox?.hidden) {
            productLightboxImage.src = item.url;
        }

        productMediaGallery.querySelectorAll('button').forEach((node, nodeIndex) => {
            node.classList.toggle('ring-2', nodeIndex === productMediaIndex);
            node.classList.toggle('ring-accent', nodeIndex === productMediaIndex);
        });

        const selected = productMediaGallery.querySelectorAll('button')[productMediaIndex];
        selected?.scrollIntoView({
            behavior: 'smooth',
            block: 'nearest',
            inline: 'center',
        });
    }

    async function loadProductMedia() {
        if (!productMediaGallery) return;
        try {
            const media = await apiFetch(
                `/api/v1/products/${productId}/media`
            );
            productMediaGallery.replaceChildren();

            if (!media.length) return;
            productMediaItems = media;
            productMediaIndex = Math.max(
                0,
                media.findIndex(item => item.is_primary)
            );

            if (productMediaPrev) productMediaPrev.hidden = media.length < 2;
            if (productMediaNext) productMediaNext.hidden = media.length < 2;

            media.forEach((item, index) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.setAttribute('aria-label', 'Показати фото товару');
                button.className =
                    'h-16 w-16 shrink-0 overflow-hidden rounded-lg border border-line bg-[#EBDFE7] p-1';

                const image = document.createElement('img');
                image.src = item.url;
                image.alt = '';
                image.loading = 'lazy';
                image.className =
                    'h-full w-full rounded-md object-contain';

                button.append(image);
                button.addEventListener('click', () => {
                    showProductMedia(index);
                });

                if (item.is_primary) {
                    button.classList.add('ring-2', 'ring-accent');
                }
                productMediaGallery.append(button);
            });

            if (productMediaPrev) {
                productMediaPrev.onclick = () => {
                    showProductMedia(productMediaIndex - 1);
                };
            }
            if (productMediaNext) {
                productMediaNext.onclick = () => {
                    showProductMedia(productMediaIndex + 1);
                };
            }

            if (productPrimaryImage) {
                productPrimaryImage.style.cursor = 'zoom-in';
                productPrimaryImage.onclick = openProductLightbox;
                showProductMedia(productMediaIndex);
            }

            productLightboxClose?.addEventListener('click', closeProductLightbox);
            productLightboxPrev?.addEventListener('click', () => {
                showProductMedia(productMediaIndex - 1);
            });
            productLightboxNext?.addEventListener('click', () => {
                showProductMedia(productMediaIndex + 1);
            });
            productLightbox?.addEventListener('click', event => {
                if (event.target === productLightbox) closeProductLightbox();
            });
        } catch (error) {
            if (error.status !== 404) {
                showToast(error.message, 'error');
            }
        }
    }

    let selectedRating = 5;

    function renderStars(selected) {
        starsContainer.replaceChildren();
        for (let rating = 1; rating <= 5; rating++) {
            const star = document.createElement('button');
            star.type = 'button';
            star.textContent = rating <= selected ? '★' : '☆';
            star.setAttribute('aria-label', `${rating} з 5`);
            star.setAttribute('aria-pressed', String(rating === selected));
            star.className =
                'h-10 w-10 text-2xl leading-10 text-accent transition hover:scale-110';
            star.addEventListener('click', () => {
                selectedRating = rating;
                renderStars(selectedRating);
            });
            starsContainer.append(star);
        }
    }

    async function loadReviews() {
        if (!reviewsContainer) return;
        try {
            const data = await apiFetch(`/api/v1/products/${productId}/reviews`);
            ratingSummary.textContent =
                data.count
                    ? `★ ${data.average.toFixed(1)} · ${data.count} відг.`
                    : 'Ще немає оцінок';

            reviewsContainer.replaceChildren();
            if (!data.reviews.length) {
                const empty = document.createElement('p');
                empty.textContent = 'Відгуків поки немає.';
                empty.className = 'rounded-xl border border-dashed border-line px-4 py-8 text-center text-sm text-ink/55';
                reviewsContainer.append(empty);
            } else {
                data.reviews.forEach(review => {
                    const card = document.createElement('article');
                    card.className = 'rounded-xl border border-line/80 px-4 py-4';
                    const head = document.createElement('div');
                    head.className = 'flex flex-wrap items-center justify-between gap-2';
                    const author = document.createElement('p');
                    author.textContent = review.author_name;
                    author.className = 'font-bold';
                    const rating = document.createElement('p');
                    rating.textContent = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
                    rating.className = 'text-sm text-accent';
                    head.append(author, rating);
                    const text = document.createElement('p');
                    text.textContent = review.text;
                    text.className = 'mt-3 whitespace-pre-wrap text-sm leading-6 text-ink/75';
                    const date = document.createElement('p');
                    date.textContent = review.created_at;
                    date.className = 'mt-2 text-xs text-ink/50';
                    card.append(head, text, date);
                    reviewsContainer.append(card);
                });
            }

            reviewHint.textContent = data.reason || 'Поділіться враженнями від товару.';
            if (data.can_review) {
                reviewForm.hidden = false;
                renderStars(selectedRating);
            } else {
                reviewForm.hidden = true;
            }
        } catch (error) {
            reviewsContainer.textContent = error.message;
            reviewHint.textContent = error.message;
        }
    }

    if (reviewForm) {
        reviewForm.addEventListener('submit', async event => {
            event.preventDefault();
            reviewError.textContent = '';
            const text = reviewForm.elements.text.value.trim();
            if (!text) {
                reviewError.textContent = 'Напишіть текст відгуку.';
                return;
            }
            const button = reviewForm.querySelector('[type="submit"]');
            button.disabled = true;
            try {
                await apiFetch(`/api/v1/products/${productId}/reviews`, {
                    method: 'POST',
                    body: {rating: selectedRating, text},
                });
                showToast('Відгук опубліковано', 'success');
                reviewForm.reset();
                await loadReviews();
            } catch (error) {
                reviewError.textContent = error.message;
            } finally {
                button.disabled = false;
            }
        });
    }

    document.addEventListener('keydown', event => {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        if (event.target instanceof HTMLInputElement ||
            event.target instanceof HTMLTextAreaElement ||
            event.target instanceof HTMLSelectElement) return;
        if (!productMediaItems.length) return;
        if (event.key === 'Escape' && !productLightbox?.hidden) {
            closeProductLightbox();
        } else if (event.key === 'ArrowLeft') {
            showProductMedia(productMediaIndex - 1);
        } else if (event.key === 'ArrowRight') {
            showProductMedia(productMediaIndex + 1);
        }
    });

    loadReviews();
    loadProductMedia();
});
