/* HIA — Main JavaScript */
document.addEventListener("DOMContentLoaded", function () {
  // Auto-dismiss toasts after 5 seconds
  document.querySelectorAll(".toast").forEach(function (toast) {
    setTimeout(function () {
      toast.remove();
    }, 5000);
  });
});
