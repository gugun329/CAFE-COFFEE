(function () {
  var sel = document.querySelector('select[data-preview]');
  if (!sel) return;
  var img = document.getElementById(sel.dataset.preview);
  sel.addEventListener('change', function () {
    img.src = img.dataset.base + sel.value;
  });
})();
