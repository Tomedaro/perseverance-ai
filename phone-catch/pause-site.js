// A sign of life from the add-on in Fennec: AsuraScans is on the screen. Nothing else has this address.
if (String(http_request_path).replace(/^\/+/, '') === 'pause/asurascans') performTask('PAI Pause', 100, 'AsuraScans', '', '', false, false, '', false);
