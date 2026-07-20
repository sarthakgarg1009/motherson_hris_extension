// Listen to all web requests made to the HRIS API to grab the Authorization header
chrome.webRequest.onBeforeSendHeaders.addListener(
  function(details) {
    // Only look for requests pointing to the api
    if (details.url.includes('/ats/api/')) {
      for (let header of details.requestHeaders) {
        if (header.name.toLowerCase() === 'authorization') {
          const token = header.value;
          // Save the token to local storage so the popup can use it
          chrome.storage.local.set({ 'hris_auth_token': token }, () => {
            console.log('HRIS Auth Token captured and saved!');
          });
          break;
        }
      }
    }
    return { requestHeaders: details.requestHeaders };
  },
  { urls: ["*://hrisone.mindeservices.com/*"] },
  ["requestHeaders", "extraHeaders"]
);
