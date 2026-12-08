const Compare = (() => {
    const COMPARE_KEY = 'lab9-compare';
    const MAX_ITEMS = 4;

    function read() {
        try {
            const value = JSON.parse(
                localStorage.getItem(COMPARE_KEY) || '[]'
            );
            return Array.isArray(value)
                ? [...new Set(value.map(Number).filter(Number.isInteger))]
                    .slice(0, MAX_ITEMS)
                : [];
        } catch {
            return [];
        }
    }

    function write(ids) {
        localStorage.setItem(
            COMPARE_KEY,
            JSON.stringify(ids.slice(0, MAX_ITEMS))
        );
        window.dispatchEvent(new Event('compare:changed'));
    }

    return {
        ids: read,
        maxItems: MAX_ITEMS,
        has(id) {
            return read().includes(Number(id));
        },
        toggle(id) {
            const numericId = Number(id);
            const ids = read();
            if (ids.includes(numericId)) {
                write(ids.filter(item => item !== numericId));
                return false;
            }
            if (ids.length >= MAX_ITEMS) {
                return null;
            }
            write([...ids, numericId]);
            return true;
        },
        remove(id) {
            write(read().filter(item => item !== Number(id)));
        },
        clear() {
            write([]);
        },
        count() {
            return read().length;
        },
    };
})();

document.addEventListener('DOMContentLoaded', () => {
    const badge = document.getElementById('compare-badge');

    function updateBadge() {
        if (badge) badge.textContent = Compare.count();
    }

    updateBadge();
    window.addEventListener('compare:changed', updateBadge);
});
