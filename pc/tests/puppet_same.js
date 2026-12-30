// 만져보기 화면의 셈(인형.js)과 위젯의 셈(cooldown_puppet.py)이 같은 손길에서 같은 값을 내는지 볼 기준을 뜬다.
// node tests/puppet_same.js <인형.js> <모델.json> <손길.json>  → 표준 출력에 결과. 부르는 쪽은 test_puppet_same.py
const fs = require('fs'), path = require('path');
const I = require(path.resolve(process.argv[2])), M = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const jobs = JSON.parse(fs.readFileSync(process.argv[4], 'utf8')), num = v => Math.round(v * 1e4) / 1e4, out = {};
for (const [name, job] of Object.entries(jobs)) {
  const U = { 자세: { 시험: job.자세 }, 반응: { 누름: [{ 인형: '시험' }] } };
  const st = I.만들기(M, { w: 9000, h: 9000, 바닥: 8000, 왼: 0, 오른: 9000 }, 7, U);
  if (job.바닥) st.무대.바닥 = st.y = job.바닥;
  st.쉼 = 1e9; st.쪽 = job.쪽; const rows = [];
  if (job.손) st.손.x = job.손[0][0], st.손.y = job.손[0][1];
  for (let i = 0; i < job.틱; i++) {
    const p = job.손 && job.손[i + 1], 당김 = !!job.당김;
    const got = I.틱(st, { 손: p ? { x: p[0], y: p[1] } : null, 누름: !!p && !당김, 잡힘: !!p && i === 0 && !당김, 늘이기: !!p && 당김, 일: (job.일 || {})[i] ? [job.일[i]] : job.자세 && i === job.때 ? [{ 때: '누름' }] : [] });
    rows.push({ 값: ['쏠림', '눌림', '흔들', '휨', '늘임', '꼬리각', '굽이', '끝', '뜀', '옆', '돌림'].map(k => num(st[k].v)).concat(num(st.흔든만큼), num(st.삐짐), num(st.말랑.v), ...st.귀.map(e => num(e.v)), ...st.발.map(e => num(e.v))).concat(num(st.길이.v), num(st.기움.v), num(st.납작.v), num(st.공 ? st.공.각 : 0)),
      그림: got.filter(g => g.판 !== '얼굴').map(g => [g.칸, ...g.m.slice(0, 4).map(num), num(g.m[4] - st.x), num(g.m[5] - st.y)]), 때: st.때, 낙하: [num(st.낙하.vx), num(st.낙하.vy)], y: num(st.y) });
  }
  out[name] = rows;
}
console.log(JSON.stringify(out));
