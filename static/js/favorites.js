const Favorites = (() => {
    const FAVORITES_KEY = 'lab9-favorites';

    function read() {
        try {
            const value = JSON.parse(
                localStorage.getItem(FAVORITES_KEY) || '[]'
            );
            return Array.isArray(value)
                ? [...new Set(value.map(Number).filter(Number.isInteger))]
                : [];
        } catch {
            return [];
        }
    }

    function write(ids) {
        localStorage.setItem(FAVORITES_KEY, JSON.stringify(ids));
        window.dispatchEvent(new Event('favorites:changed'));
    }

    return {
        ids: read,
        has(id) {
            return read().includes(Number(id));
        },
        toggle(id) {
            const numericId = Number(id);
            const ids = read();
            const exists = ids.includes(numericId);
            write(exists
                ? ids.filter(item => item !== numericId)
                : [...ids, numericId]);
            return !exists;
        },
        remove(id) {
            write(read().filter(item => item !== Number(id)));
        },
        count() {
            return read().length;
        },
    };
})();

document.addEventListener('DOMContentLoaded', () => {
    const badge = document.getElementById('favorites-badge');

    function updateBadge() {
        if (badge) badge.textContent = Favorites.count();
    }

    updateBadge();
    window.addEventListener('favorites:changed', updateBadge);
});
