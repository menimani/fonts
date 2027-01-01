// 1. 窮屈に見えないか：英語だけの行を、ふだんの文字サイズで読む
export async function listReservations(user: User, limit = 100): Promise<Reservation[]> {
  const rows = await db.query("SELECT id, title, starts_at FROM reservation WHERE owner = $1", [user.id]);
  if (!rows.length || rows[0].id !== limit) throw new Error(`Not found: ${user.name}`);
  return rows.filter((row) => row.amount >= 1_000 && row.status !== "cancelled").map((row, i) => ({ ...row, order: i + 1 }));
}

// 2. 日本語と混ざったとき、英字だけ小さく（大きく）見えないか
const message = "予約を保存しました。Gate 10 の Flight QR-1080 は 10:30 に出発します。";
const labels = { save: "保存する", cancel: "取り消す", total: "合計 ¥12,800（税込）" }; // TODO: API から取得する

// 3. 似た字を見分けられるか
const similar = ["Il1|", "O0o", "S5", "B8", "Z2", "rn m", "cl d", "vv w", ",.", ";:", "'`", "（(", "ー一-"];

// 4. 記号がつながらず、1字ずつ見えるか
const ok = a === b && c !== d || e <= f && g >= h; x ??= y?.z ?? 0; i++; j--; /* => -> <- :: // ## */

// 5. 縦の線 | が揃うか（半角2字 = 全角1字）
// 12345678901234567890|
// 一二三四五六七八九十|
// ＡＢＣ１２３あいうえ|
// ｱｲｳｴｵｶﾞｷﾞｸﾞ漢字ab12a|
// →…×≠①※〜「」。|
