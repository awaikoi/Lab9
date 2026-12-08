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
});
