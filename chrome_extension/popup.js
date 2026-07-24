const TARGET_HOURS = 9 * 3600 + 15 * 60; // 9 hours 15 mins in seconds
const MAX_EARLY_LEAVE = 2 * 3600; // 2 hours in seconds

document.addEventListener('DOMContentLoaded', () => {
  // 1. Get the token from storage
  chrome.storage.local.get(['hris_auth_token'], function(result) {
    const token = result.hris_auth_token;
    if (!token) {
      showError("No auth token found.");
      return;
    }
    
    // 2. Calculate date range (Attendance cycle: 26th to 25th)
    const today = new Date();
    const fromDate = new Date();
    const toDate = new Date();
    
    if (today.getDate() <= 25) {
      // We are in the cycle ending on the 25th of the current month
      fromDate.setMonth(today.getMonth() - 1);
      fromDate.setDate(26);
      toDate.setDate(25);
    } else {
      // We are in the new cycle starting on the 26th of the current month
      fromDate.setDate(26);
      toDate.setMonth(today.getMonth() + 1);
      toDate.setDate(25);
    }
    
    const formatDate = (date) => {
      const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
      return `${date.getDate().toString().padStart(2, '0')}-${months[date.getMonth()]}-${date.getFullYear()}`;
    };

    const url = `https://hrisone.mindeservices.com/ats/api/InOutTime/GetInOutTimeDetail?employeeID=undefined&dateFrom=${formatDate(fromDate)}&dateTo=${formatDate(toDate)}`;
    
    // 3. Fetch Data
    fetch(url, {
      method: 'GET',
      headers: {
        'Authorization': token,
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      }
    })
    .then(response => {
      if (!response.ok) throw new Error('API Error: ' + response.status);
      return response.text(); 
    })
    .then(text => {
      let data;
      try {
        data = JSON.parse(text);
        if (typeof data === 'string') {
          data = JSON.parse(data); // In case of double stringified JSON
        }
      } catch (e) {
        throw new Error('Invalid JSON received');
      }
      processData(data);
    })
    .catch(err => {
      showError(err.message);
    });
  });
});

function showError(msg) {
  document.getElementById('loader').classList.add('hidden');
  const errDiv = document.getElementById('error-message');
  errDiv.classList.remove('hidden');
  errDiv.querySelector('p').textContent = msg;
}

function processData(data) {
  let records = data;
  if (!Array.isArray(records)) {
    // Try to find array inside dict
    for (let key in records) {
      if (Array.isArray(records[key])) {
        records = records[key];
        break;
      }
    }
  }

  if (!Array.isArray(records)) {
    showError("Could not find records in the API response.");
    return;
  }

  let totalEarlyLeaveUsedSeconds = 0;
  const earlyLeaveDays = [];
  
  let todayRecord = null;
  const todayStr = new Date().toISOString().split('T')[0];

  records.forEach(row => {
    let date = row.entry_date || row.Date || row.date || '';
    if (date.includes('T')) date = date.split('T')[0];
    
    const inTime = row.InTime || row.inTime || '-';
    const outTime = row.OutTime || row.outTime || '-';
    const totalHoursStr = row.totalhrs || row.TotalHours || '0:00';
    
    if (date === todayStr) {
      todayRecord = { date, inTime, outTime };
    }
    
    let workedSeconds = 0;

    if (inTime !== '-' && inTime !== 'WOF') {
      const inParts = String(inTime).split(':');
      if (inParts.length >= 2) {
        const inSecsForLate = parseInt(inParts[0]) * 3600 + parseInt(inParts[1]) * 60;
        if (inSecsForLate > 10 * 3600) {
          const lateSecs = inSecsForLate - 10 * 3600;
          totalEarlyLeaveUsedSeconds += lateSecs;
          const lateH = Math.floor(lateSecs / 3600);
          const lateM = Math.floor((lateSecs % 3600) / 60);
          earlyLeaveDays.push({
            date,
            shortfallStr: `${lateH}h ${lateM}m`,
            type: 'Late In'
          });
        }
      }
    }

    if (inTime !== '-' && inTime !== 'WOF' && outTime !== '-' && outTime !== '' && outTime !== inTime) {
      const inParts = String(inTime).split(':');
      const outParts = String(outTime).split(':');
      if (inParts.length >= 2 && outParts.length >= 2) {
        let inSecs = parseInt(inParts[0]) * 3600 + parseInt(inParts[1]) * 60;
        if (inSecs < 8 * 3600) {
          inSecs = 8 * 3600; // Cap start time to 8:00 AM
        }
        let outSecs = parseInt(outParts[0]) * 3600 + parseInt(outParts[1]) * 60;
        if (outSecs < inSecs) {
          outSecs += 24 * 3600; // Handle past midnight
        }
        workedSeconds = outSecs - inSecs;
      }
    }
    
    if (workedSeconds > 0 && workedSeconds < TARGET_HOURS) {
      const shortfall = TARGET_HOURS - workedSeconds;
      totalEarlyLeaveUsedSeconds += shortfall;
      
      const sfH = Math.floor(shortfall / 3600);
      const sfM = Math.floor((shortfall % 3600) / 60);
      
      earlyLeaveDays.push({
        date,
        shortfallStr: `${sfH}h ${sfM}m`,
        type: 'Early Leave'
      });
    }
  });

  if (!todayRecord && records.length > 0) {
    const lastRow = records[records.length - 1];
    let d = lastRow.entry_date || '';
    if (d.includes('T')) d = d.split('T')[0];
    todayRecord = { 
      date: d, 
      inTime: lastRow.InTime || '-', 
      outTime: lastRow.OutTime || '-' 
    };
  }

  updateUI(todayRecord, totalEarlyLeaveUsedSeconds, earlyLeaveDays);
}

function updateUI(todayRecord, usedSeconds, earlyLeaveDays) {
  document.getElementById('loader').classList.add('hidden');
  document.getElementById('content').classList.remove('hidden');

  let currentLeaveSeconds = null;

  if (todayRecord) {
    document.getElementById('today-in').textContent = todayRecord.inTime;
    document.getElementById('today-out').textContent = todayRecord.outTime === '' ? '-' : todayRecord.outTime;
    
    // Calculate leave time if punched in but not out
    if (todayRecord.inTime !== '-' && todayRecord.inTime !== 'WOF' && (todayRecord.outTime === todayRecord.inTime || !todayRecord.outTime)) {
      const parts = todayRecord.inTime.split(':');
      if (parts.length === 2) {
        let inSeconds = parseInt(parts[0]) * 3600 + parseInt(parts[1]) * 60;
        if (inSeconds < 8 * 3600) {
          inSeconds = 8 * 3600; // Cap start time to 8:00 AM
        }
        const leaveSeconds = inSeconds + TARGET_HOURS;
        currentLeaveSeconds = leaveSeconds;
        
        let leaveH = Math.floor(leaveSeconds / 3600);
        let leaveM = Math.floor((leaveSeconds % 3600) / 60);
        
        const ampm = leaveH >= 12 ? 'PM' : 'AM';
        let dispH = leaveH > 12 ? leaveH - 12 : leaveH;
        if (dispH === 0) dispH = 12;
        
        const timeStr = `${dispH.toString().padStart(2, '0')}:${leaveM.toString().padStart(2, '0')} ${ampm}`;
        document.getElementById('leave-time').textContent = timeStr;
        document.getElementById('leave-target-box').classList.remove('hidden');
      }
    }
  }

  const usedH = Math.floor(usedSeconds / 3600);
  const usedM = Math.floor((usedSeconds % 3600) / 60);
  document.getElementById('used-leave').textContent = `${usedH}h ${usedM}m`;
  
  let leftSeconds = MAX_EARLY_LEAVE - usedSeconds;
  let isExceeded = false;
  if (leftSeconds < 0) {
    leftSeconds = 0;
    isExceeded = true;
  }
  
  const leftH = Math.floor(leftSeconds / 3600);
  const leftM = Math.floor((leftSeconds % 3600) / 60);
  
  const leftEl = document.getElementById('left-leave');
  leftEl.textContent = `${leftH}h ${leftM}m`;

  if (currentLeaveSeconds !== null && !isExceeded && leftSeconds > 0) {
    const earlyLeaveSeconds = currentLeaveSeconds - leftSeconds;
    let elH = Math.floor(earlyLeaveSeconds / 3600);
    let elM = Math.floor((earlyLeaveSeconds % 3600) / 60);
    
    const ampm = elH >= 12 ? 'PM' : 'AM';
    let dispH = elH > 12 ? elH - 12 : elH;
    if (dispH === 0) dispH = 12;
    
    document.getElementById('early-checkout-time').textContent = `${dispH.toString().padStart(2, '0')}:${elM.toString().padStart(2, '0')} ${ampm}`;
    document.getElementById('early-leave-checkout-box').classList.remove('hidden');
  }

  if (currentLeaveSeconds !== null) {
    const timerEl = document.getElementById('time-left-timer');
    const boxEl = document.getElementById('time-left-box');
    boxEl.classList.remove('hidden');
    
    if (window.countdownInterval) clearInterval(window.countdownInterval);
    
    const updateTimer = () => {
      const now = new Date();
      let currentSecs = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds();
      
      if (currentLeaveSeconds > 24 * 3600 && currentSecs < 12 * 3600) {
        currentSecs += 24 * 3600;
      }
      
      const diff = currentLeaveSeconds - currentSecs;
      
      if (diff <= 0) {
        timerEl.textContent = "0h 0m 0s (Completed)";
        timerEl.style.color = "var(--success)";
        clearInterval(window.countdownInterval);
      } else {
        const h = Math.floor(diff / 3600);
        const m = Math.floor((diff % 3600) / 60);
        const s = diff % 60;
        timerEl.textContent = `${h}h ${m}m ${s}s`;
      }
    };
    
    updateTimer();
    window.countdownInterval = setInterval(updateTimer, 1000);
  }
  
  const percentage = Math.min((usedSeconds / MAX_EARLY_LEAVE) * 100, 100);
  const bar = document.getElementById('progress-bar');
  // Small delay to allow CSS transition to animate
  setTimeout(() => {
    bar.style.width = `${percentage}%`;
  }, 100);
  
  if (percentage > 80) {
    bar.style.backgroundColor = 'var(--danger)';
    if (isExceeded) {
       leftEl.style.color = 'var(--danger)';
       leftEl.textContent = `EXCEEDED! (0h 0m)`;
    }
  } else if (percentage > 50) {
    bar.style.backgroundColor = 'var(--warning)';
  }

  const listEl = document.getElementById('early-leave-list');
  if (earlyLeaveDays.length === 0) {
    listEl.innerHTML = '<li style="color: var(--text-muted); justify-content: center; border: none;">No early leaves taken!</li>';
  } else {
    earlyLeaveDays.reverse().forEach(day => {
      const li = document.createElement('li');
      
      const leftDiv = document.createElement('div');
      leftDiv.style.display = 'flex';
      leftDiv.style.alignItems = 'center';

      const dateSpan = document.createElement('span');
      dateSpan.textContent = day.date;
      
      const typeSpan = document.createElement('span');
      typeSpan.textContent = day.type || 'Early Leave';
      typeSpan.style.fontSize = '10px';
      typeSpan.style.padding = '2px 6px';
      typeSpan.style.borderRadius = '4px';
      typeSpan.style.backgroundColor = (day.type === 'Late In') ? '#ef4444' : '#f59e0b';
      typeSpan.style.color = 'white';
      typeSpan.style.marginLeft = '8px';
      typeSpan.style.textTransform = 'uppercase';
      typeSpan.style.fontWeight = 'bold';
      
      leftDiv.appendChild(dateSpan);
      leftDiv.appendChild(typeSpan);

      const timeSpan = document.createElement('span');
      timeSpan.textContent = day.shortfallStr;
      timeSpan.style.fontWeight = '600';
      timeSpan.style.color = (day.type === 'Late In') ? '#ef4444' : 'var(--warning)';
      
      li.appendChild(leftDiv);
      li.appendChild(timeSpan);
      listEl.appendChild(li);
    });
  }
}
