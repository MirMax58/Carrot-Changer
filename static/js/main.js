// Інтерактивність інтерфейсу: меню сповіщень, фільтри обмінів і швидкий пошук.

const notificationButton = document.getElementById("notificationButton");
const notificationMenu = document.getElementById("notificationMenu");

if (notificationButton && notificationMenu) {
  notificationButton.addEventListener("click", () => {
    notificationMenu.classList.toggle("show");
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".notification-wrap")) {
      notificationMenu.classList.remove("show");
    }
  });
}

document.querySelectorAll(".tab-button").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab-button").forEach((tab) => tab.classList.remove("active"));
    button.classList.add("active");

    const filter = button.dataset.filter;
    document.querySelectorAll(".exchange-card").forEach((card) => {
      card.hidden = filter !== "all" && card.dataset.direction !== filter;
    });
  });
});

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    document.querySelector(".global-search input")?.focus();
  }
});
