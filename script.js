const bar = document.querySelector('.categories');
const strip = bar.querySelector('.nav-strip');
const categories = [...strip.querySelectorAll('a')].map(link => ({
    link, section: document.getElementById(link.hash.slice(1))
}));
const popular = document.querySelector('.popular-carousel');
const compact = matchMedia('(max-width: 1020px)');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

// Native links keep the section URL, keyboard focus and browser history in sync.
let current;
function updateCategory() {
    const edge = bar.getBoundingClientRect().bottom + 32;
    let active;
    for (const entry of categories) {
        if (entry.section.hidden || (entry.section.id === 'popular' && popular.hidden)) continue;
        if (!active || entry.section.getBoundingClientRect().top <= edge) active = entry;
    }
    if (current === active) return;
    current?.link.removeAttribute('aria-current');
    current = active;
    if (!active) return;
    const { link } = active;
    link.setAttribute('aria-current', 'location');
    const offset = link.getBoundingClientRect().left - strip.getBoundingClientRect().left;
    if (offset < 0 || offset + link.offsetWidth > strip.clientWidth - 14) {
        strip.scrollLeft += offset - (strip.clientWidth - link.offsetWidth) / 2;
    }
}
window.addEventListener('scroll', updateCategory, { passive: true });
window.addEventListener('resize', () => {
    current?.link.removeAttribute('aria-current');
    current = null;
    updateCategory();
});
updateCategory();

document.querySelectorAll('details').forEach(details => {
    document.addEventListener('click', event => {
        if (!details.contains(event.target) || event.target.closest('a')) details.open = false;
    });
    details.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            details.open = false;
            details.querySelector('summary').focus();
        }
    });
});

// Filter the canonical list only, so featured dishes never count twice.
const search = bar.querySelector('.search');
const input = search.querySelector('input');
const statusLine = document.querySelector('.results');
const dishes = [...document.querySelectorAll('.list-item')].map(row => ({
    row, text: [
        row.querySelector('.item-name').textContent,
        row.querySelector('.item-desc')?.textContent,
        row.closest('.menu-column').querySelector('h3')?.textContent
            || row.closest('section').querySelector('h2').textContent
    ].join(' ').toLowerCase()
}));
const columns = document.querySelectorAll('.menu-column');
const sections = document.querySelectorAll('.menu-section');
const menu = document.getElementById('menu');
search.hidden = false;

function filterDishes() {
    // Keep search local and literal, including pasted text and restored input.
    const query = input.value.slice(0, input.maxLength).trim().toLowerCase();
    const words = query.split(/\s+/);
    let count = 0;
    for (const { row, text } of dishes) {
        row.hidden = !words.every(word => text.includes(word));
        if (!row.hidden) count++;
    }
    for (const column of columns) column.hidden = !column.querySelector('.list-item:not([hidden])');
    for (const section of sections) section.hidden = !section.querySelector('.menu-column:not([hidden])');
    if (popular) popular.hidden = !!query;
    statusLine.textContent = !query ? '' : count ? `${count} ${count === 1 ? 'dish' : 'dishes'} found`
        : 'No dishes found. Try a different name or ingredient.';
    updateCategory();
}

function clearSearch() {
    input.value = '';
    search.classList.remove('expanded');
    search.querySelector('button').setAttribute('aria-expanded', 'false');
    filterDishes();
}

search.querySelector('button').addEventListener('click', event => {
    search.classList.add('expanded');
    event.currentTarget.setAttribute('aria-expanded', 'true');
    menu.scrollIntoView();
    input.focus({ preventScroll: true });
});
input.addEventListener('keydown', event => {
    if (event.key === 'Enter') input.blur();
});
input.addEventListener('input', () => {
    filterDishes();
    menu.scrollIntoView();
});
function closeSearch() {
    clearSearch();
    (compact.matches ? search.querySelector('button') : input).focus({ preventScroll: true });
    menu.scrollIntoView();
}
search.querySelector('button:last-child').addEventListener('click', closeSearch);
search.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
        event.preventDefault();
        closeSearch();
    }
});
compact.addEventListener('change', () => {
    search.classList.toggle('expanded', compact.matches && !!input.value);
    search.querySelector('button').setAttribute('aria-expanded', String(search.classList.contains('expanded')));
});
document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener('click', () => {
        if (input.value || search.classList.contains('expanded')) clearSearch();
    });
});
window.addEventListener('hashchange', () => {
    if (input.value) {
        clearSearch();
        document.getElementById(location.hash.slice(1))?.scrollIntoView();
    }
});

// Native swipe and scroll snapping, with buttons for keyboard and pointer users.
if (popular) {
    const track = popular.querySelector('.carousel-track');
    const controls = popular.querySelector('.carousel-controls');
    const arrows = popular.querySelector('.carousel-arrows');
    const [previous, next] = arrows.children;
    const dots = [...controls.children];
    const slides = [...track.children];
    function updateControls() {
        arrows.hidden = controls.hidden = slides.length < 2 || track.scrollWidth <= track.clientWidth;
        if (controls.hidden) return;
        previous.disabled = track.scrollLeft <= 1;
        next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 1;
        const step = slides[1].offsetLeft - slides[0].offsetLeft;
        const index = next.disabled ? slides.length - 1 : Math.round(track.scrollLeft / step);
        dots.forEach((dot, i) => dot.setAttribute('aria-current', String(i === index)));
    }
    function showSlide(index) {
        if (!slides[index]) return;
        track.scrollTo({
            left: slides[index].offsetLeft - slides[0].offsetLeft,
            behavior: reducedMotion.matches ? 'instant' : 'smooth'
        });
    }
    dots.forEach((dot, index) => dot.addEventListener('click', () => showSlide(index)));
    for (const [button, step] of [[previous, -1], [next, 1]]) {
        button.addEventListener('click', () => {
            const width = slides[1].offsetLeft - slides[0].offsetLeft;
            showSlide(Math.round(track.scrollLeft / width) + step);
        });
    }
    track.addEventListener('scroll', updateControls, { passive: true });
    new ResizeObserver(updateControls).observe(track);
}

const photo = document.getElementById('photo');
if (photo.showModal) {
    document.querySelectorAll('.dish-photo').forEach(link => link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        const caption = document.createElement('figcaption');
        caption.textContent = link.parentNode.querySelector('h3, .item-name').textContent;
        if (link.querySelector('.art-label')) caption.textContent += ' (illustration)';
        const image = link.querySelector('img').cloneNode();
        image.loading = 'eager';
        image.src = link.href;
        photo.querySelector('figure').replaceChildren(image, caption);
        photo.showModal();
    }));
}
document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
}));

// Load Google's own attributed content only on request, once per page.
const reviews = document.getElementById('reviews');
if (reviews?.showModal) {
    const widget = reviews.querySelector('gmp-place-details');
    const message = reviews.querySelector('[role=status]');
    let requested = false;
    function unavailable() {
        message.hidden = false;
        message.textContent = 'Reviews are unavailable here. Open Google Maps to see reviews and photos.';
        widget.hidden = true;
    }
    document.querySelectorAll('[data-reviews]').forEach(link => link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        reviews.showModal();
        if (requested) return;
        requested = true;
        const timeout = setTimeout(unavailable, 12000);
        widget.addEventListener('gmp-load', () => {
            clearTimeout(timeout);
            widget.hidden = false;
            message.hidden = true;
        });
        widget.addEventListener('gmp-error', unavailable);
        const loader = document.createElement('script');
        loader.src = 'https://maps.googleapis.com/maps/api/js?libraries=places&v=weekly&key='
            + encodeURIComponent(reviews.dataset.key);
        loader.onerror = unavailable;
        document.head.append(loader);
    }));
}
