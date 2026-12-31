// The one thing the page hears from the window around it: a menu item, or a file dropped on the icon.
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("shell", {
  on: (heard) => ipcRenderer.on("do", (_event, what, file) => heard(what, file)),
});
