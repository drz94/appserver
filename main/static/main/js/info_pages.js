(function () {
    "use strict";
    const items = document.querySelectorAll(".sidebar-panel .list-item[data-section]");
    const sections = document.querySelectorAll(".info-section[data-section]");

    items.forEach(function (item) {
        item.addEventListener("click", function () {
            items.forEach(function (i) {
                i.classList.toggle("active", i === item);
            });
            sections.forEach(function (s) {
                s.classList.toggle("active", s.dataset.section === item.dataset.section);
            });
        });
    });
})();