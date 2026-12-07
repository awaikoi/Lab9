document.addEventListener('DOMContentLoaded', () => {
    const revealTargets = 'main > header, main > section, main > article, main > form, main > div > section, main > div > article, .home-feature';

    if (!('IntersectionObserver' in window) ||
        window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        return;
    }

    const observer = new IntersectionObserver(entries => {
        entries.forEach(entry => {
            if (!entry.isIntersecting) return;
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
        });
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' });

    function observeTargets(root = document) {
        root.querySelectorAll(revealTargets).forEach(target => {
            if (target.classList.contains('reveal')) return;
            target.classList.add('reveal');
            observer.observe(target);
        });
    }

    observeTargets();
    document.documentElement.classList.add('motion-ready');

    const content = document.querySelector('main');
    if (!content) return;

    const mutations = new MutationObserver(records => {
        records.forEach(record => {
            record.addedNodes.forEach(node => {
                if (node instanceof Element) {
                    if (node.matches(revealTargets)) {
                        node.classList.add('reveal');
                        observer.observe(node);
                    }
                    observeTargets(node);
                }
            });
        });
    });

    mutations.observe(content, { childList: true, subtree: true });
});
