document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('addToCart');

    button.addEventListener('click', () => {
        Cart.add(Number(button.dataset.productId));
        showToast(`«${button.dataset.productName}» додано до кошика`, 'success');
    });
});
