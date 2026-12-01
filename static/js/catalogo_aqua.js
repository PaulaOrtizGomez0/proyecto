'use strict';
document.querySelectorAll('.smcat-quantity').forEach(function (group) {
  const input = group.querySelector('input');
  group.querySelectorAll('[data-smcat-step]').forEach(function (button) {
    button.addEventListener('click', function () {
      const delta = Number(button.dataset.smcatStep);
      const value = Number(input.value);
      input.value = String(Math.max(1, (Number.isSafeInteger(value) && value >= 1 ? value : 1) + delta));
    });
  });
});
