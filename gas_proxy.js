// gas_proxy.js
// Google Apps Script (GAS) Code
// Deploy this as a Web App with "Anyone" access.

var CACHE = CacheService.getScriptCache();
var LIST_KEY = "job_list";

function doPost(e) {
  var mode = e.parameter.mode;
  
  // 1. Enqueue job
  if (mode === 'enqueue') {
    var id = Math.random().toString(36).substring(2, 15);
    var payload = e.postData.contents;
    // Store payload in Cache (max 6 hours)
    CACHE.put("q_" + id, payload, 21600);
    
    // Add id to the queue list
    var list = getList();
    list.push(id);
    setList(list);
    
    return ContentService.createTextOutput(JSON.stringify({id: id}))
      .setMimeType(ContentService.MimeType.JSON);
  }
  
  // 2. Complete job (Return result)
  if (mode === 'complete') {
    var id = e.parameter.id;
    var result = e.postData.contents;
    // Store result in Cache
    CACHE.put("r_" + id, result, 21600);
    return ContentService.createTextOutput("OK");
  }
}

function doGet(e) {
  var mode = e.parameter.mode;
  
  // 3. Worker polling for job
  if (mode === 'poll_job') {
    var list = getList();
    if (list.length === 0) {
      return ContentService.createTextOutput(JSON.stringify({error: "empty"}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    var id = list.shift();
    setList(list);
    var payload = CACHE.get("q_" + id);
    return ContentService.createTextOutput(JSON.stringify({id: id, payload: payload}))
      .setMimeType(ContentService.MimeType.JSON);
  }
  
  // 4. Client polling for result
  if (mode === 'poll_result') {
    var id = e.parameter.id;
    var result = CACHE.get("r_" + id);
    if (!result) {
      return ContentService.createTextOutput(JSON.stringify({status: "pending"}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    // Return the raw result (could be JSON string or text)
    return ContentService.createTextOutput(result);
  }
}

function getList() {
  var l = CACHE.get(LIST_KEY);
  try {
    return l ? JSON.parse(l) : [];
  } catch (e) {
    return [];
  }
}

function setList(list) {
  CACHE.put(LIST_KEY, JSON.stringify(list), 21600);
}
