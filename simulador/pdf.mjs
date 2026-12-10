// PDF mínimo, sin dependencias: una boleta de una página con Helvetica.
// Los textos van en WinAnsi (latin1), así que tildes y ñ salen bien.

const esc = (s) => String(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');

export function boletaPDF({ negocio, boleta, pedido, cliente }) {
  const L = [];
  const t = (x, y, tam, txt, negrita = false) => L.push(`BT /${negrita ? 'F2' : 'F1'} ${tam} Tf ${x} ${y} Td (${esc(txt)}) Tj ET`);
  t(50, 790, 16, negocio.nombre, true);
  t(50, 772, 10, `RUC ${negocio.ruc} · ${negocio.direccion}`);
  t(380, 790, 12, 'BOLETA DE VENTA ELECTRÓNICA', true);
  t(380, 772, 12, `${boleta.serie}-${String(boleta.numero).padStart(8, '0')}`, true);
  t(50, 740, 10, `Fecha de emisión: ${boleta.fecha.slice(0, 10)}`);
  t(50, 726, 10, `Cliente: ${cliente?.nombre || 'Cliente varios'} · Tel. ${pedido.telefono}`);
  t(50, 712, 10, `Pedido: ${pedido.codigo}`);
  L.push('0.8 w 50 700 m 545 700 l S');
  t(50, 686, 10, 'Cant.', true); t(90, 686, 10, 'Descripción', true); t(400, 686, 10, 'P. unit.', true); t(480, 686, 10, 'Importe', true);
  let y = 668;
  for (const it of pedido.items) {
    t(50, y, 10, String(it.cantidad)); t(90, y, 10, it.nombre.slice(0, 55));
    t(400, y, 10, it.precio.toFixed(2)); t(480, y, 10, (it.precio * it.cantidad).toFixed(2));
    y -= 16;
  }
  L.push(`0.8 w 50 ${y + 4} m 545 ${y + 4} l S`);
  const total = pedido.total, base = total / 1.18, igv = total - base;
  t(380, y - 14, 10, `Op. gravada: S/ ${base.toFixed(2)}`);
  t(380, y - 28, 10, `IGV 18 %: S/ ${igv.toFixed(2)}`);
  t(380, y - 46, 12, `TOTAL: S/ ${total.toFixed(2)}`, true);
  t(50, y - 80, 9, `Hash: ${boleta.hash}`);
  t(50, y - 94, 9, `Estado SUNAT: ${boleta.estado} · ${boleta.descripcion}`);
  t(50, 60, 9, 'DOCUMENTO SIMULADO PARA PRÁCTICA. No tiene validez tributaria.', true);

  const contenido = L.join('\n');
  const objs = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>',
    `<< /Length ${Buffer.byteLength(contenido, 'latin1')} >>\nstream\n${contenido}\nendstream`,
  ];
  let pdf = '%PDF-1.4\n';
  const offs = [];
  objs.forEach((o, i) => { offs.push(Buffer.byteLength(pdf, 'latin1')); pdf += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const xref = Buffer.byteLength(pdf, 'latin1');
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n${offs.map((o) => `${String(o).padStart(10, '0')} 00000 n \n`).join('')}`;
  pdf += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, 'latin1');
}
