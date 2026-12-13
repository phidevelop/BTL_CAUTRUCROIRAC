# Đề tài 5 – Phân tích số lá và cấu trúc phân nhánh của cây quản lý phân cấp bến bãi

Bài tập lớn học phần Cấu trúc rời rạc – UTH (GVHD: Bùi Trọng Hiếu).

## Chạy chương trình

```
pip install -r requirements.txt
python tests/test_all.py      # 9 kiểm thử tự động
python main.py --all          # chạy toàn bộ 12 phần, xuất output/ và web_demo.html
python main.py                # menu tương tác
python main.py --all --tau 0.4 --k 1.5   # đổi ngưỡng τ và hệ số dải k
```

Mở `web_demo.html` bằng trình duyệt để dùng giao diện web (không cần máy chủ).

## Cấu trúc

```
main.py                 Điểm chạy: --all, --interactive
web_demo.html           Giao diện web độc lập (sinh từ assets/web_template.html)
src/models.py           Unit, RootedTree: kiểm tra cây hợp lệ, BFS, số lá cây con
src/datasets.py         Dữ liệu chính (84 đỉnh, 69 bến), 2 ví dụ đề, sinh cây m-phân/ngẫu nhiên
src/analysis.py         Thống kê tầng, fan-out/σ/CV, so sánh và kiểm chứng cây m-phân, hiệu năng
src/rebalance.py        Đề xuất tách/gộp, độ nhạy τ và k
src/visualize.py        Vẽ 11 hình
tests/test_all.py       9 kiểm thử (đối chiếu DFS độc lập và NetworkX)
data/                   CSV/JSON của 3 bộ dữ liệu
output/                 ket_qua.json, ket_qua_chay.txt, hình PNG, cây sau tái cân bằng
```

## Định dạng dữ liệu

- `units.csv`: `id,name,kind,cluster,trips_per_day` với kind ∈ {tru_so, chi_nhanh, khu_vuc, ben_xe}
- `edges.csv`: `parent,child`
