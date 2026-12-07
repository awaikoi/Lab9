document.addEventListener('DOMContentLoaded', () => {
    const finePointer = window.matchMedia('(pointer:fine)').matches;
    const reducedMotion = window.matchMedia(
        '(prefers-reduced-motion: reduce)'
    ).matches;

    if (finePointer && !reducedMotion) {
        let targetX = 0;
        let targetY = 0;
        let currentX = 0;
        let currentY = 0;

        window.addEventListener('pointermove', event => {
            const centerX = window.innerWidth / 2;
            const centerY = window.innerHeight / 2;
            const strengthX = Math.min(window.innerWidth * 0.025, 28);
            const strengthY = Math.min(window.innerHeight * 0.025, 28);

            targetX = ((centerX - event.clientX) / centerX) * strengthX;
            targetY = ((centerY - event.clientY) / centerY) * strengthY;
        }, { passive: true });

        window.addEventListener('pointerleave', () => {
            targetX = 0;
            targetY = 0;
        });

        function animateBackground() {
            currentX += (targetX - currentX) * 0.075;
            currentY += (targetY - currentY) * 0.075;

            document.documentElement.style.setProperty(
                '--background-cursor-x',
                `${currentX.toFixed(2)}px`
            );
            document.documentElement.style.setProperty(
                '--background-cursor-y',
                `${currentY.toFixed(2)}px`
            );

            requestAnimationFrame(animateBackground);
        }

        requestAnimationFrame(animateBackground);
    }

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
