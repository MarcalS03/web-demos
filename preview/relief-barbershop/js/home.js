// Marks today's row in the opening hours, using the shop's own time zone rather than the visitor's.
(function () {
  var day = new Intl.DateTimeFormat('en-IE', { weekday: 'long', timeZone: 'Europe/Dublin' }).format(new Date());
  var row = document.querySelector('.hours tr[data-day="' + day + '"]');
  if (row) row.className = 'today';
})();
