// ─── API Helpers ──────────────────────────────────

async function apiCall(url, method, body) {
    const options = { method, headers: { 'Content-Type': 'application/json' } };
    if (body) options.body = JSON.stringify(body);
    const res = await fetch(url, options);
    return res.json();
}

function exportExcel(type) {
    const urls = { all: '/api/export', nuocmia: '/api/export/nuocmia', giuxe: '/api/export/giuxe', kho: '/api/export/kho' };
    window.location.href = urls[type] || urls.all;
    closeExportDropdown();
}

// ─── Export Dropdown ──────────────────────────────

function toggleExportDropdown() {
    const menu = document.getElementById('export-menu');
    menu.classList.toggle('show');
}

function closeExportDropdown() {
    const menu = document.getElementById('export-menu');
    if (menu) menu.classList.remove('show');
}

// Close dropdown when clicking outside
document.addEventListener('click', function(e) {
    const dropdown = document.getElementById('export-dropdown');
    if (dropdown && !dropdown.contains(e.target)) {
        closeExportDropdown();
    }
});

// ─── Tab Navigation ───────────────────────────────

function switchTab(tab, btn) {
    document.querySelectorAll('.tab-content').forEach(el => el.style.display = 'none');

    // Remove active from all visible tab buttons in navbar
    document.querySelectorAll('.navbar-tabs .tab-btn').forEach(el => el.classList.remove('active'));

    // Also remove active from hidden helper buttons
    document.querySelectorAll('#tab-btn-excel, #tab-btn-ai').forEach(el => el.classList.remove('active'));

    if (btn) btn.classList.add('active');

    const tabEl = document.getElementById('tab-' + tab);
    if (tabEl) tabEl.style.display = 'block';

    if (tab === 'doanhthu') loadDoanhThu();
    if (tab === 'nuocmia') loadNuocMia();
    if (tab === 'giuxe') loadGiuxe();
    if (tab === 'kho') loadKho();
    if (tab === 'excel-nhanh') {
        const savedKey = localStorage.getItem('gemini_api_key');
        if (savedKey) {
            document.getElementById('gemini-api-key').value = savedKey;
        }
    }
}

// ─── Nước Mía ─────────────────────────────────────

async function banNuocMia(type, price) {
    await apiCall('/api/nuocmia', 'POST', { type, price, qty: 1 });
    loadNuocMia();
}

async function loadNuocMia() {
    const data = await apiCall('/api/nuocmia');
    const tbody = document.getElementById('nuocmia-table');
    if (data.orders.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="empty"><span class="empty-state-icon">🛒</span><span class="empty-state-text">Chưa có đơn hàng nào</span></td></tr>';
    } else {
        tbody.innerHTML = data.orders.map(o => `
            <tr>
                <td>${o.type === 'ly' ? 'Ly' : 'Lít'}</td>
                <td>${o.qty}</td>
                <td><strong>${o.total.toLocaleString()}đ</strong></td>
                <td>${o.created_at}</td>
                <td>
                    <button class="btn btn-primary btn-sm" onclick="moSuaNuocMia(${o.id}, '${o.type}', ${o.price}, ${o.qty})">Sửa</button>
                    <button class="btn btn-danger btn-sm" onclick="xoaNuocMia(${o.id})">Xóa</button>
                </td>
            </tr>
        `).join('');
    }
    document.getElementById('grand-total').textContent =
        `${data.grand_total.toLocaleString()}đ`;
}

async function xoaNuocMia(id) {
    if (!confirm('Bạn có chắc muốn xóa đơn hàng này?')) return;
    const result = await apiCall('/api/nuocmia/' + id, 'DELETE');
    if (result.error) return alert(result.error);
    loadNuocMia();
}

function moSuaNuocMia(id, type, price, qty) {
    document.getElementById('edit-id').value = id;
    document.getElementById('edit-type').value = type;
    document.getElementById('edit-price').value = price;
    document.getElementById('edit-qty').value = qty;
    document.getElementById('edit-modal').style.display = 'flex';
}

function closeEditModal() {
    document.getElementById('edit-modal').style.display = 'none';
}

async function saveEditNuocMia() {
    const id = document.getElementById('edit-id').value;
    const type = document.getElementById('edit-type').value;
    const price = parseInt(document.getElementById('edit-price').value);
    const qty = parseInt(document.getElementById('edit-qty').value);

    if (!price || price < 0 || !qty || qty < 1) {
        return alert('Vui lòng nhập giá và số lượng hợp lệ!');
    }

    const result = await apiCall('/api/nuocmia/' + id, 'PUT', { type, price, qty });
    if (result.error) return alert(result.error);

    closeEditModal();
    loadNuocMia();
}

// ─── Giữ Xe ───────────────────────────────────────

async function xeVao() {
    const bienSo = document.getElementById('bien-so').value.trim();
    const loaiVe = document.getElementById('loai-ve').value;
    if (!bienSo) return alert('Vui lòng nhập biển số xe');
    const result = await apiCall('/api/giuxe/in', 'POST', { bien_so: bienSo, loai_ve: loaiVe });
    if (result.error) return alert(result.error);
    document.getElementById('bien-so').value = '';
    loadGiuxe();
}

async function xeRa() {
    const bienSo = document.getElementById('bien-so').value.trim();
    if (!bienSo) return alert('Vui lòng nhập biển số xe');
    const result = await apiCall('/api/giuxe/out', 'POST', { bien_so: bienSo });
    if (result.error) return alert(result.error);
    alert(`Phí giữ xe: ${result.tien_thu.toLocaleString()}đ`);
    document.getElementById('bien-so').value = '';
    loadGiuxe();
}

async function dangKyVeThang() {
    const bienSo = document.getElementById('bien-so-thang').value.trim();
    if (!bienSo) return alert('Vui lòng nhập biển số xe');
    const result = await apiCall('/api/giuxe/register-month', 'POST', { bien_so: bienSo });
    if (result.error) return alert(result.error);
    alert(`Đăng ký thành công! Phí: ${result.phi.toLocaleString()}đ`);
    document.getElementById('bien-so-thang').value = '';
}

async function loadGiuxe() {
    const data = await apiCall('/api/giuxe/active');
    const tbody = document.getElementById('giuxe-table');
    if (data.vehicles.length === 0) {
        tbody.innerHTML = '<tr><td colspan="3" class="empty"><span class="empty-state-icon">🏍️</span><span class="empty-state-text">Không có xe nào đang gửi</span></td></tr>';
    } else {
        tbody.innerHTML = data.vehicles.map(v => `
            <tr>
                <td><strong>${v.bien_so}</strong></td>
                <td><span class="badge badge-${v.loai_ve}">${v.loai_ve === 'ngay' ? 'Vé Ngày' : 'Vé Tháng'}</span></td>
                <td>${v.gio_vao}</td>
            </tr>
        `).join('');
    }
}

// ─── Kho & Nhập Hàng ─────────────────────────────────

async function loadKho() {
    await loadTonKho();
    await loadNhapHang();
    await loadNguyenLieuSelect();
}

async function loadTonKho() {
    const data = await apiCall('/api/tonkho');
    const tbody = document.getElementById('tonkho-table');
    if (data.items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" class="empty"><span class="empty-state-icon">📦</span><span class="empty-state-text">Ch\u01b0a c\u00f3 nguy\u00ean li\u1ec7u n\u00e0o. B\u1ea5m "+ Th\u00eam" \u0111\u1ec3 t\u1ea1o.</span></td></tr>';
    } else {
        tbody.innerHTML = data.items.map(i => {
            const isLow = i.ton_kho <= i.muc_canh_bao;
            const stockClass = isLow ? 'stock-low' : 'stock-ok';
            const badge = isLow ? '<span class="badge badge-warning">Th\u1ea5p</span>' : '<span class="badge badge-ok">\u0110\u1ee7</span>';
            return `
            <tr>
                <td><strong>${i.ten}</strong> <small class="text-muted">(${i.don_vi})</small></td>
                <td class="${stockClass}">${i.ton_kho}</td>
                <td>${badge}</td>
                <td>
                    <button class="btn btn-primary btn-sm" onclick="moSuaNguyenLieu(${i.id}, '${i.ten}', '${i.don_vi}', ${i.ton_kho}, ${i.muc_canh_bao})">S\u1eeda</button>
                    <button class="btn btn-danger btn-sm" onclick="xoaNguyenLieu(${i.id}, '${i.ten}')">X\u00f3a</button>
                </td>
            </tr>`;
        }).join('');
    }
}

async function loadNguyenLieuSelect() {
    const data = await apiCall('/api/tonkho');
    const select = document.getElementById('nhap-nguyen-lieu');
    select.innerHTML = '<option value="">-- Ch\u1ecdn nguy\u00ean li\u1ec7u --</option>' +
        data.items.map(i => `<option value="${i.id}">${i.ten} (${i.don_vi})</option>`).join('');
}

async function loadNhapHang() {
    const data = await apiCall('/api/nhaphang');
    const tbody = document.getElementById('nhaphang-table');
    if (data.imports.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="empty"><span class="empty-state-icon">📋</span><span class="empty-state-text">Ch\u01b0a nh\u1eadp h\u00e0ng h\u00f4m nay</span></td></tr>';
    } else {
        tbody.innerHTML = data.imports.map(r => {
            const soLuong = Number(r.so_luong);
            const donGia = soLuong > 0 ? Math.round(r.gia_nhap / soLuong) : 0;
            return `
            <tr>
                <td>${r.ten}</td>
                <td><strong>${soLuong}</strong> <small class="text-muted">${r.don_vi}</small></td>
                <td>${r.gia_nhap.toLocaleString()}\u0111</td>
                <td>${donGia.toLocaleString()}\u0111/${r.don_vi}</td>
                <td>${r.ghi_chu || '-'}</td>
                <td>${r.created_at}</td>
            </tr>`;
        }).join('');
    }
}

async function nhapHang() {
    const nguyen_lieu_id = parseInt(document.getElementById('nhap-nguyen-lieu').value);
    const so_luong = parseFloat(document.getElementById('nhap-so-luong').value);
    const gia_nhap = parseInt(document.getElementById('nhap-gia').value) || 0;
    const ghi_chu = document.getElementById('nhap-ghi-chu').value.trim();

    if (!nguyen_lieu_id) return alert('Vui l\u00f2ng ch\u1ecdn nguy\u00ean li\u1ec7u!');
    if (!so_luong || so_luong <= 0) return alert('Vui l\u00f2ng nh\u1eadp s\u1ed1 l\u01b0\u1ee3ng!');

    const result = await apiCall('/api/nhaphang', 'POST', { nguyen_lieu_id, so_luong, gia_nhap, ghi_chu });
    if (result.error) return alert(result.error);

    document.getElementById('nhap-so-luong').value = '';
    document.getElementById('nhap-gia').value = '';
    document.getElementById('nhap-ghi-chu').value = '';
    loadKho();
}

// --- Modal Nguyên Liệu ---

function moThemNguyenLieu() {
    document.getElementById('nl-modal-title').textContent = 'Th\u00eam Nguy\u00ean Li\u1ec7u';
    document.getElementById('nl-id').value = '';
    document.getElementById('nl-ten').value = '';
    document.getElementById('nl-don-vi').value = 'kg';
    document.getElementById('nl-ton-kho').value = '0';
    document.getElementById('nl-canh-bao').value = '5';
    document.getElementById('nl-modal').style.display = 'flex';
}

function moSuaNguyenLieu(id, ten, donVi, tonKho, canhBao) {
    document.getElementById('nl-modal-title').textContent = 'S\u1eeda Nguy\u00ean Li\u1ec7u';
    document.getElementById('nl-id').value = id;
    document.getElementById('nl-ten').value = ten;
    document.getElementById('nl-don-vi').value = donVi;
    document.getElementById('nl-ton-kho').value = tonKho;
    document.getElementById('nl-canh-bao').value = canhBao;
    document.getElementById('nl-modal').style.display = 'flex';
}

function closeNlModal() {
    document.getElementById('nl-modal').style.display = 'none';
}

async function saveNguyenLieu() {
    const id = document.getElementById('nl-id').value;
    const ten = document.getElementById('nl-ten').value.trim();
    const don_vi = document.getElementById('nl-don-vi').value.trim();
    const ton_kho = parseFloat(document.getElementById('nl-ton-kho').value) || 0;
    const muc_canh_bao = parseFloat(document.getElementById('nl-canh-bao').value) || 5;

    if (!ten) return alert('Vui l\u00f2ng nh\u1eadp t\u00ean nguy\u00ean li\u1ec7u!');
    if (!don_vi) return alert('Vui l\u00f2ng nh\u1eadp \u0111\u01a1n v\u1ecb!');

    const body = { ten, don_vi, ton_kho, muc_canh_bao };
    let result;
    if (id) {
        result = await apiCall('/api/tonkho/' + id, 'PUT', body);
    } else {
        result = await apiCall('/api/tonkho', 'POST', body);
    }
    if (result.error) return alert(result.error);

    closeNlModal();
    loadKho();
}

async function xoaNguyenLieu(id, ten) {
    if (!confirm('X\u00f3a nguy\u00ean li\u1ec7u "' + ten + '" v\u00e0 to\u00e0n b\u1ed9 l\u1ecbch s\u1eed nh\u1eadp?')) return;
    const result = await apiCall('/api/tonkho/' + id, 'DELETE');
    if (result.error) return alert(result.error);
    loadKho();
}

// --- Tạo Excel Nhanh ---

async function taoExcelNhanh() {
    const apiKey = document.getElementById('gemini-api-key').value.trim();
    if (apiKey) {
        localStorage.setItem('gemini_api_key', apiKey);
    } else {
        localStorage.removeItem('gemini_api_key');
    }

    const fileInput = document.getElementById('invoice-image');
    const files = fileInput.files;
    if (files.length === 0) return alert('Vui lòng chọn hình ảnh!');

    const excelType = document.getElementById('excel-type').value;

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
        formData.append('files', files[i]);
    }
    formData.append('api_key', apiKey);
    formData.append('excel_type', excelType);

    const statusEl = document.getElementById('tao-excel-status');
    const btn = document.getElementById('btn-tao-excel');

    statusEl.textContent = '\u0110ang x\u1eed l\u00fd h\u00ecnh \u1ea3nh... (c\u00f3 th\u1ec3 m\u1ea5t v\u00e0i gi\u00e2y)';
    statusEl.className = 'excel-status show info';
    btn.disabled = true;

    try {
        const res = await fetch('/api/excel-nhanh', {
            method: 'POST',
            body: formData
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || 'C\u00f3 l\u1ed7i x\u1ea3y ra');
        }

        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `excel-nhanh-${new Date().getTime()}.xlsx`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);

        statusEl.textContent = '\u0110\u00e3 t\u1ea1o Excel th\u00e0nh c\u00f4ng!';
        statusEl.className = 'excel-status show success';
    } catch (e) {
        statusEl.textContent = 'L\u1ed7i: ' + e.message;
        statusEl.className = 'excel-status show error';
    } finally {
        btn.disabled = false;
    }
}

// Load mặc định khi trang xong
document.addEventListener('DOMContentLoaded', () => {
    loadDoanhThu();
    loadNuocMia();
});

// --- Trợ Lý AI ---
async function askAssistant() {
    const inputEl = document.getElementById('assistant-input');
    const question = inputEl.value.trim();
    if (!question) return;

    const chatBox = document.getElementById('chat-box');

    // Add User message
    const userMsg = document.createElement('div');
    userMsg.className = 'chat-msg-user';
    userMsg.innerHTML = `<span>${question}</span>`;
    chatBox.appendChild(userMsg);

    inputEl.value = '';
    inputEl.disabled = true;
    document.getElementById('btn-ask').disabled = true;
    chatBox.scrollTop = chatBox.scrollHeight;

    // Loading indicator
    const loadingMsg = document.createElement('div');
    loadingMsg.className = 'chat-loading';
    loadingMsg.innerText = 'Đang suy nghĩ...';
    chatBox.appendChild(loadingMsg);
    chatBox.scrollTop = chatBox.scrollHeight;

    try {
        const res = await apiCall('/api/assistant', 'POST', { message: question });
        chatBox.removeChild(loadingMsg);

        const aiMsg = document.createElement('div');
        aiMsg.className = 'chat-msg-ai';
        const reply = res.error ? `Lỗi: ${res.error}` : res.reply;
        aiMsg.innerHTML = `<span>${reply.replace(/\\n/g, '<br>')}</span>`;
        chatBox.appendChild(aiMsg);
    } catch (e) {
        chatBox.removeChild(loadingMsg);
        const err = document.createElement('div');
        err.style.color = 'red';
        err.style.padding = '8px';
        err.innerText = 'Lỗi kết nối: ' + e.message;
        chatBox.appendChild(err);
    }

    inputEl.disabled = false;
    document.getElementById('btn-ask').disabled = false;
    inputEl.focus();
    chatBox.scrollTop = chatBox.scrollHeight;
}

// ─── Doanh thu Dashboard ───────────────────────────

function formatCurrency(num) {
    if (num == null || isNaN(num)) return '0\u0111';
    return num.toLocaleString() + '\u0111';
}

async function loadDoanhThu() {
    const activeFilter = document.querySelector('.filter-btn.active');
    const filter = activeFilter ? activeFilter.dataset.filter : 'day';
    const data = await apiCall('/api/doanhthu?filter=' + filter);

    document.getElementById('dt-tong-doanh-thu').textContent = formatCurrency(data.summary.tong_doanh_thu);
    document.getElementById('dt-tong-so-don').textContent = data.summary.tong_so_don;
    document.getElementById('dt-nuoc-mia').textContent = formatCurrency(data.summary.nuoc_mia);
    document.getElementById('dt-giu-xe').textContent = formatCurrency(data.summary.giu_xe);

    drawRevenueChart(data.series, data.filter);

    const tbody = document.getElementById('doanhthu-table');
    if (data.series.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="empty"><span class="empty-state-icon">📊</span><span class="empty-state-text">Kh\u00f4ng c\u00f3 d\u1eef li\u1ec7u</span></td></tr>';
    } else {
        tbody.innerHTML = data.series.map(s => {
            let label = s.period;
            if (data.filter === 'hour') {
                label = s.period + ':00';
            } else if (label.length === 10) {
                const p = label.split('-');
                label = p[2] + '/' + p[1];
            }
            return '<tr>' +
                '<td>' + label + '</td>' +
                '<td>' + formatCurrency(s.nuoc_mia) + '</td>' +
                '<td>' + formatCurrency(s.giu_xe) + '</td>' +
                '<td><strong>' + formatCurrency(s.doanh_thu) + '</strong></td>' +
                '<td>' + s.so_don + '</td>' +
            '</tr>';
        }).join('');
    }
}

function switchRevenueFilter(filter, btn) {
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    loadDoanhThu();
}

function drawRevenueChart(series, filter) {
    const canvas = document.getElementById('revenue-chart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const W = rect.width;
    const H = rect.height;
    const PAD = { top: 16, right: 16, bottom: 40, left: 60 };
    const cw = W - PAD.left - PAD.right;
    const ch = H - PAD.top - PAD.bottom;

    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, W, H);

    if (series.length === 0) {
        ctx.fillStyle = '#94a3b8';
        ctx.font = '14px Inter, system-ui';
        ctx.textAlign = 'center';
        ctx.fillText('Kh\u00f4ng c\u00f3 d\u1eef li\u1ec7u', W / 2, H / 2);
        return;
    }

    const maxVal = Math.max(...series.map(s => s.doanh_thu), 1);
    const gap = cw / series.length;
    const barW = Math.min(gap * 0.6, 32);

    // Grid lines
    ctx.strokeStyle = '#f1f5f9';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
        const y = PAD.top + ch - (i / 4) * ch;
        ctx.beginPath();
        ctx.moveTo(PAD.left, y);
        ctx.lineTo(W - PAD.right, y);
        ctx.stroke();
        ctx.fillStyle = '#94a3b8';
        ctx.font = '10px Inter, system-ui';
        ctx.textAlign = 'right';
        ctx.fillText(formatCurrency(Math.round((maxVal / 4) * i)), PAD.left - 6, y + 3);
    }

    // Bars with rounded tops
    series.forEach((s, i) => {
        const x = PAD.left + i * gap + (gap - barW) / 2;
        const bh = Math.max((s.doanh_thu / maxVal) * ch, 0);
        const y = PAD.top + ch - bh;

        const grad = ctx.createLinearGradient(x, y, x, PAD.top + ch);
        grad.addColorStop(0, '#2563eb');
        grad.addColorStop(1, '#93c5fd');
        ctx.fillStyle = grad;

        // Draw rounded bar
        const r = Math.min(barW / 2, 4);
        if (bh > r * 2) {
            ctx.beginPath();
            ctx.moveTo(x, PAD.top + ch);
            ctx.lineTo(x, y + r);
            ctx.arcTo(x, y, x + r, y, r);
            ctx.lineTo(x + barW - r, y);
            ctx.arcTo(x + barW, y, x + barW, y + r, r);
            ctx.lineTo(x + barW, PAD.top + ch);
            ctx.closePath();
            ctx.fill();
        } else if (bh > 0) {
            ctx.fillRect(x, y, barW, bh);
        }

        if (bh > 18 && s.doanh_thu > 0) {
            ctx.fillStyle = '#fff';
            ctx.font = 'bold 9px Inter, system-ui';
            ctx.textAlign = 'center';
            ctx.fillText(formatCurrency(s.doanh_thu), x + barW / 2, y + 12);
        } else if (s.doanh_thu > 0) {
            ctx.fillStyle = '#1e293b';
            ctx.font = '9px Inter, system-ui';
            ctx.textAlign = 'center';
            ctx.fillText(formatCurrency(s.doanh_thu), x + barW / 2, y - 4);
        }

        ctx.fillStyle = '#64748b';
        ctx.font = '9px Inter, system-ui';
        ctx.textAlign = 'center';
        let label = s.period;
        if (filter === 'hour') label = s.period + 'h';
        else if (label.length === 10) {
            const p = label.split('-');
            label = p[2] + '/' + p[1];
        }
        ctx.fillText(label, PAD.left + i * gap + gap / 2, PAD.top + ch + 16);
    });
}

let _chartResizeTimer;
window.addEventListener('resize', () => {
    clearTimeout(_chartResizeTimer);
    _chartResizeTimer = setTimeout(loadDoanhThu, 250);
});
