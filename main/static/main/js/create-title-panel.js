class PanelHeaderManager {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
    }

    // Добавить кнопки действий
    addActionButtons(buttons) {
        this.container.innerHTML = '';
        buttons.forEach(btn => {
            const button = document.createElement('button');
            button.className = 'action-btn';
            button.title = btn.title;
            button.innerHTML = btn.icon;
            if (btn.disabled) button.disabled = true;
            if (btn.onClick) button.addEventListener('click', btn.onClick);
            this.container.appendChild(button);
        });
    }

    // Добавить выпадающее меню
    addDropdown(label, items) {
        this.container.innerHTML = `
            <div class="panel-header-dropdown">
                <button class="panel-header-dropdown-toggle">${label} ▾</button>
                <div class="panel-header-dropdown-menu">
                    ${items.map(item => `
                        <div class="panel-header-dropdown-item" data-action="${item.action}">
                            ${item.label}
                        </div>
                    `).join('')}
                </div>
            </div>
        `;

        const toggle = this.container.querySelector('.panel-header-dropdown-toggle');
        const menu = this.container.querySelector('.panel-header-dropdown-menu');

        toggle.addEventListener('click', (e) => {
            e.stopPropagation();
            menu.classList.toggle('show');
        });

        // Закрыть при клике вне
        document.addEventListener('click', () => menu.classList.remove('show'));

        // Обработка кликов по пунктам
        menu.querySelectorAll('.panel-header-dropdown-item').forEach(item => {
            item.addEventListener('click', () => {
                const action = item.dataset.action;
                const handler = items.find(i => i.action === action)?.onClick;
                if (handler) handler();
                menu.classList.remove('show');
            });
        });
    }

    // Добавить фильтр (select)
    addFilter(options, onChange) {
        const select = document.createElement('select');
        select.className = 'operation-filter';
        options.forEach(opt => {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.label;
            select.appendChild(option);
        });
        select.addEventListener('change', (e) => onChange(e.target.value));
        this.container.appendChild(select);
    }

    // Очистить
    clear() {
        this.container.innerHTML = '';
    }
}

// Пример использования:
// const headerManager = new PanelHeaderManager('main-panel-dynamic');
// headerManager.addDropdown('Действия', [
//     { label: 'Экспорт', action: 'export', onClick: () => console.log('export') },
//     { label: 'Печать', action: 'print', onClick: () => console.log('print') }
// ]);