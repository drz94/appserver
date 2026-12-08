/**
 * create-panel-title.js
 * Управление динамическим контентом в panel-header.
 * Позволяет добавлять кнопки, выпадающие меню, фильтры и т.д.
 */

class PanelTitleManager {
    /**
     * @param {string} dynamicContainerId — id контейнера .panel-header-dynamic
     * @param {string} titleId — id элемента с заголовком
     */
    constructor(dynamicContainerId, titleId) {
        this.container = document.getElementById(dynamicContainerId);
        this.titleEl = document.getElementById(titleId);
    }

    /**
     * Изменить заголовок панели
     */
    setTitle(text) {
        if (this.titleEl) {
            this.titleEl.textContent = text;
        }
    }

    /**
     * Очистить динамический контейнер
     */
    clear() {
        if (this.container) {
            this.container.innerHTML = '';
        }
    }

    /**
     * Добавить select (например, operationFilter)
     * @param {Object} options
     * @param {string} options.id — id элемента
     * @param {string} options.className — доп. класс
     * @param {Array} options.items — [{value, label}]
     * @param {Function} options.onChange — callback(value)
     * @param {boolean} options.hidden — скрыт ли изначально
     */
    addSelect({ id, className = '', items = [], onChange, hidden = false }) {
        const select = document.createElement('select');
        select.id = id;
        select.className = className;
        if (hidden) select.hidden = true;

        items.forEach(item => {
            const opt = document.createElement('option');
            opt.value = item.value;
            opt.textContent = item.label;
            select.appendChild(opt);
        });

        if (onChange) {
            select.addEventListener('change', (e) => onChange(e.target.value));
        }

        this.container.appendChild(select);
        return select;
    }

    /**
     * Добавить выпадающее меню
     * @param {string} label — текст кнопки
     * @param {Array} items — [{label, action, onClick, separator}]
     * @returns {HTMLElement} — элемент меню для внешнего управления
     */
    addDropdown(label, items) {
        const wrapper = document.createElement('div');
        wrapper.className = 'panel-dropdown';

        const toggle = document.createElement('button');
        toggle.className = 'panel-dropdown-toggle';
        toggle.type = 'button';
        toggle.textContent = label;

        const menu = document.createElement('div');
        menu.className = 'panel-dropdown-menu';

        items.forEach(item => {
            if (item.separator) {
                const sep = document.createElement('div');
                sep.className = 'panel-dropdown-item panel-dropdown-item--separator';
                menu.appendChild(sep);
                return;
            }
            const el = document.createElement('div');
            el.className = 'panel-dropdown-item';
            el.textContent = item.label;
            el.dataset.action = item.action || '';
            if (item.onClick) {
                el.addEventListener('click', () => {
                    item.onClick();
                    menu.classList.remove('show');
                });
            }
            menu.appendChild(el);
        });

        toggle.addEventListener('click', (e) => {
            e.stopPropagation();
            // Закрыть все другие dropdown
            document.querySelectorAll('.panel-dropdown-menu.show').forEach(m => {
                if (m !== menu) m.classList.remove('show');
            });
            menu.classList.toggle('show');
        });

        wrapper.appendChild(toggle);
        wrapper.appendChild(menu);
        this.container.appendChild(wrapper);

        return menu;
    }

    /**
     * Добавить кнопку
     */
    addButton({ text, className = '', onClick, id }) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.textContent = text;
        btn.className = className;
        if (id) btn.id = id;
        if (onClick) btn.addEventListener('click', onClick);
        this.container.appendChild(btn);
        return btn;
    }

    /**
     * Показать/скрыть элемент по id
     */
    toggleElement(id, show) {
        const el = document.getElementById(id);
        if (el) {
            el.hidden = !show;
        }
    }
}

// Закрытие dropdown при клике вне
document.addEventListener('click', () => {
    document.querySelectorAll('.panel-dropdown-menu.show').forEach(m => {
        m.classList.remove('show');
    });
});