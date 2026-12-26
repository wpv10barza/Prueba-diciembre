export function wav(samples) {
    const n = Math.min(samples.length, 400000), bytes = new Uint8Array(44 + n * 2), v = new DataView(bytes.buffer);
    const put = (i, s) => bytes.set(new TextEncoder().encode(s), i);
    put(0, 'RIFF');
    put(8, 'WAVEfmt ');
    put(36, 'data');
    for (const [i, x] of [[4, 36 + n * 2], [16, 16], [24, 16000], [28, 32000], [40, n * 2]])
        v.setUint32(i, x, true);
    for (const [i, x] of [[20, 1], [22, 1], [32, 2], [34, 16]])
        v.setUint16(i, x, true);
    samples.subarray(0, n).forEach((x, i) => v.setInt16(44 + 2 * i, Math.max(-32768, Math.min(32767, Math.round(x * 32768))), true));
    return bytes;
}
export async function commit(api, row, before, operations) {
    const fresh = await api('/panel/row/' + row);
    if (Object.keys(before).some(k => before[k] !== fresh[k]))
        throw Error('La fila cambió. Vuelve a buscar.');
    const base = '/review/proposals';
    const p = await api(base, { row, matched: String(before.F), operations });
    const url = base + '/' + encodeURIComponent(p.id);
    if (!p.id || p.row !== row || p.status !== 'proposed' || p.operations.length !== operations.length ||
        operations.some((o, i) => o.columna_actualizar !== p.operations[i].columna_actualizar || o.valor_actualizar !== p.operations[i].valor_actualizar))
        throw Error('Propuesta incompatible.');
    const approved = await api(url + '/approve', {});
    if (approved.status !== 'approved' || approved.id !== p.id)
        throw Error('Aprobación pendiente.');
    const r = await api(url + '/apply', {});
    if (r.status !== 'applied' || r.verified_changes?.length !== operations.length || !r.verified_changes.every((x) => x.verified === true))
        throw Error('Resultado sin verificar.');
}
if (typeof document !== 'undefined')
    start();
function start() {
    const el = (id) => document.getElementById(id);
    const state = el('state'), cmd = el('command'), mic = el('mic'), review = el('review'), rows = el('rows'), confirm = el('confirm');
    const clear = () => { rows.replaceChildren(); review.hidden = true; confirm.onclick = null; };
    for (const id of ['command', 'operator', 'device'])
        el(id).oninput = () => { clear(); state.textContent = 'Vuelve a buscar para revisar.'; };
    const api = async (path, body) => {
        const voice = path.startsWith('/device/'), token = el(voice ? 'device' : 'operator').value.trim();
        if (!token)
            throw Error('Falta el token ' + (voice ? 'del dispositivo.' : 'T26.'));
        const r = await fetch('/api' + path, { method: body === undefined ? 'GET' : 'POST', cache: 'no-store', redirect: 'error',
            headers: { 'Content-Type': 'application/json', [voice ? 'X-3C-Device-Token' : 'X-T26-Token']: token }, body: JSON.stringify(body) });
        if (!r.ok)
            throw Error('Error HTTP ' + r.status + '. Revisa el acceso y la hoja.');
        return r.json();
    };
    async function run(job) {
        const lock = (b) => document.querySelectorAll('input,textarea,button').forEach(x => x.disabled = b);
        lock(true);
        state.textContent = 'Procesando…';
        try {
            await job();
        }
        catch (e) {
            clear();
            state.textContent = e instanceof Error ? e.message : 'Error inesperado.';
        }
        finally {
            lock(false);
        }
    }
    el('search').onclick = () => run(async () => {
        clear();
        const text = cmd.value.trim();
        if (!text)
            throw Error('Escribe o dicta un cambio.');
        const d = await api('/extract', { text }), ops = d.operaciones;
        const query = d.tarea_id || d.tarea_buscada;
        if (!query || !ops?.length || new Set(ops.map(o => o.columna_actualizar)).size !== ops.length)
            throw Error('Precisa la tarea y el cambio.');
        await api('/index/sheet/rebuild', {});
        const matches = (await api('/index/sheet/search', { query })).matches;
        state.textContent = matches.length ? ((d.motivo_revision || '') + ' Elige la fila correcta o reformula la instrucción.') : 'Sin resultados. Prueba con el identificador.';
        for (const m of matches) {
            const b = document.createElement('button'), row = m.sheet_row;
            b.textContent = 'Fila ' + row + ' · ' + m.TareaId + ' · ' + m.Nombre + ' · ' + m.EstrategiaId;
            rows.append(b);
            b.onclick = () => run(async () => {
                review.hidden = true;
                const a = await api('/panel/row/' + row);
                if (a.A !== m.EstrategiaId || a.E !== m.TareaId || a.F !== m.Nombre || ops.some(o => !(o.columna_actualizar in a)))
                    throw Error('Datos incompatibles. Vuelve a buscar.');
                state.textContent = 'Revisa los valores antes de confirmar.';
                el('changes').textContent = [b.textContent, ...ops.map(o => o.encabezado + ' · ' + o.columna_actualizar + row + '\nActual  ' + (a[o.columna_actualizar] === '' ? '(vacío)' : a[o.columna_actualizar]) + '\nNuevo  ' + JSON.stringify(o.valor_actualizar))].join('\n\n');
                review.hidden = false;
                confirm.onclick = () => run(async () => {
                    clear();
                    try {
                        await commit(api, row, a, ops);
                    }
                    catch (e) {
                        throw Error(String(e) + ' Comprueba la hoja antes de reintentar.');
                    }
                    state.textContent = 'Cambio verificado en la fila ' + row + '.';
                });
            });
        }
    });
    const record = () => run(async () => {
        clear();
        if (!navigator.mediaDevices || !window.MediaRecorder)
            throw Error('Usa HTTPS y un navegador con micrófono.');
        if (!el('device').value.trim())
            throw Error('Ingresa el token del dispositivo.');
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const chunks = [];
        try {
            const rec = new MediaRecorder(stream);
            rec.ondataavailable = e => chunks.push(e.data);
            await new Promise((resolve, reject) => {
                rec.start();
                const stop = () => { if (rec.state === 'recording')
                    rec.stop(); };
                const timer = setTimeout(stop, 25000);
                mic.disabled = false;
                mic.textContent = 'Detener';
                mic.onclick = stop;
                state.textContent = 'Grabando…';
                rec.onstop = () => { clearTimeout(timer); resolve(); };
                rec.onerror = () => { clearTimeout(timer); reject(Error('Falló la grabación.')); };
            });
        }
        finally {
            stream.getTracks().forEach(t => t.stop());
            mic.disabled = true;
            mic.onclick = record;
            mic.textContent = 'Grabar voz · 25 s';
        }
        state.textContent = 'Transcribiendo…';
        const ctx = new OfflineAudioContext(1, 400000, 16000), src = ctx.createBufferSource();
        src.buffer = await ctx.decodeAudioData(await new Blob(chunks).arrayBuffer());
        src.connect(ctx.destination);
        src.start();
        const bytes = wav((await ctx.startRendering()).getChannelData(0).subarray(0, src.buffer.length));
        let s = '';
        for (let i = 0; i < bytes.length; i += 8192)
            s += String.fromCharCode(...bytes.subarray(i, i + 8192));
        cmd.value = (await api('/device/v1/voice/transcribe', { audio_base64: btoa(s), mime_type: 'audio/wav' })).transcript;
        state.textContent = 'Corrige el dictado si hace falta y toca Buscar.';
    });
    mic.onclick = record;
}
