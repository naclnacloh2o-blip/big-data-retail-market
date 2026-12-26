#!/usr/bin/env python3
"""Tạo bảng gán nhãn Nhóm 9. Chỉ đọc sources.json và SQLite đã chốt ngày.

    python3 scripts/generate_labeling_sheet.py --as-of 2026-12-25
    python3 scripts/generate_labeling_sheet.py --output /tmp/nhom9-moi.xlsx

Dùng Python 3.10+ chuẩn và Node với @oai/artifact-tool từ runtime Codex.
Có thể đặt LABEL_NODE, LABEL_NODE_MODULES nếu dùng runtime khác. Không cần
mạng, không cài thêm gói. Chọn đường dẫn mới nếu sổ cũ đã có người điền.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
import gzip
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATALOG = ROOT / "code/daily_crawler/sources.json"
DEST = ROOT / "docs/labeling/Bang_Gan_Nhan_San_Pham_Nhom9.xlsx"
PEOPLE = [
    ("1_Khoi", "Nguyễn Minh Khôi", "202416249"),
    ("2_Don", "Trần Quí Đôn", "20235039"),
    ("3_Khanh", "Đặng Hữu Khanh", "20235116"),
    ("4_Manh", "Phạm Ngọc Mạnh", "202416277"),
]
SOURCES = ("cellphones", "fptshop", "hoangha", "tiki", "samsung_us", "samsung_kr", "apple_us", "apple_kr")
PRIORITIES = ("1_VN_CHINH", "2_QUOC_TE")
TABS = ["0_Tong_Quan_Tien_Do", "Huong_Dan_Gan_Nhan", *(p[0] for p in PEOPLE), "5_Ngoai_Pham_Vi_Laptop"]
HEADERS = """STT Da_Lam Uu_Tien Nguon Thi_Truong URL_San_Pham Ten_Parser_Hien_Tai_Doc Gia_Trang_Thai_Parser_Doc
Loai_Trang Hang_SX Model_Chuan Mang_4G_5G RAM_GB_Mac_Dinh Dung_Luong_GB_Mac_Dinh Mau_Sac_Mac_Dinh
SKU_Tren_Trang Co_Nhieu_Variant Liet_Ke_Cac_Variant_Khac Trang_Thai_Hang Gia_Mua_Thuong_Xac_Nhan
Co_Bay_Gia_Khac Kieu_Anh_SP Parser_Hien_Tai_Dung_Khong Ghi_Chu_Parse_Va_Loi""".split()
DROPS = {
    "I": "SINGLE_VARIANT MULTI_VARIANT_PAGE DISCONTINUED_NO_PRICE CATEGORY_LIST REDIRECT_404 NON_PHONE".split(),
    "L": "5G 4G KHONG_RO".split(),
    "Q": ["CO", "KHONG"],
    "S": "IN_STOCK OUT_OF_STOCK DISCONTINUED PREORDER REDIRECT_404 UNKNOWN".split(),
    "U": "KHONG CO_GIA_THU_CU_TRA_GOP CO_GIA_GOI_Y_DE_NHAM CHI_CO_KHOANG_GIA LAN_SAN_PHAM_KHAC NHIEU_BAY".split(),
    "V": "ANH_THEO_MAU ANH_CHUNG_MODEL KHONG_CO_ANH".split(),
    "W": "DUNG SAI_GIA SAI_TRANG_THAI THIEU_CAU_HINH CAN_HOP_NHOM".split(),
}
STATUS = {"InStock": "IN_STOCK", "OutOfStock": "OUT_OF_STOCK", "PreOrder": "PREORDER",
          "Preorder": "PREORDER", "Discontinued": "DISCONTINUED", "SoldOut": "OUT_OF_STOCK"}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def database(source, cutoff):
    eligible = [p for p in (DATA / source).glob("????-??-??/daily.sqlite3")
                if date.fromisoformat(p.parent.name) <= cutoff]
    check(eligible, f"Thiếu SQLite cho {source} đến ngày {cutoff}")
    path = max(eligible)
    for suffix in ("-wal", "-journal"):
        aux = Path(str(path) + suffix)
        check(not aux.exists() or not aux.stat().st_size, f"SQLite chưa đóng sổ: {path}")
    return path


def tidy(value):
    return " ".join(html.unescape(str(value or "")).split())


def money(amount, currency):
    if amount is None:
        return "Thiếu giá"
    value = Decimal(str(amount))
    text = f"{value:,.2f}" if currency == "USD" else f"{value:,.0f}"
    return text.translate(str.maketrans(".,", ",.")) + " " + (currency or "")


def read_body(db, rid):
    sha, z = db.execute("SELECT raw_sha256, raw_gzip FROM requests WHERE request_id=?", (rid,)).fetchone()
    if not z:
        return ""
    raw = gzip.decompress(z)
    check(not sha or hashlib.sha256(raw).hexdigest() == sha, f"Sai SHA-256 {rid}")
    return raw.decode("utf-8", "replace")


def price_ranges(text):
    """Khoảng JSON-LD là thông tin bổ sung. Không dùng lowPrice làm giá mua thẳng."""
    values = []
    for part in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', text, re.I | re.S):
        try:
            stack = [json.loads(part, parse_float=str)]
        except ValueError:
            continue
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                if node.get("@type") == "AggregateOffer" and node.get("lowPrice") is not None:
                    low, high = node["lowPrice"], node.get("highPrice")
                    unit = node.get("priceCurrency")
                    values.append(money(low, unit) + (" – " + money(high, unit) if high is not None else " (từ)"))
                stack.extend(node.values())
    return list(dict.fromkeys(values))


def reference(db, source, url, req, products, observations):
    """Đọc trường do crawler lưu theo request_id, giữ nguyên khóa truy vấn trên URL."""
    rid, status = req
    items, prices = products[rid], observations[rid]
    brand = next((tidy(p["brand_raw"]) for p in items if p.get("brand_raw")), "")
    if not brand:
        brand = {"apple_us": "Apple", "apple_kr": "Apple",
                 "samsung_us": "Samsung", "samsung_kr": "Samsung"}.get(source, "")
    if status != 200:
        return ["Không đọc được tên", f"HTTP {status} / " + ("REDIRECT" if status and 300 <= status < 400 else "ERROR"), brand]
    model = parse_qs(urlparse(url).query).get("modelCode", [""])[0]
    if model:
        def match(row):
            return str(row.get("source_product_id", "")).casefold() == model.casefold()
        items, prices = list(filter(match, items)), list(filter(match, prices))
        if len(items) != 1:
            return [f"Chưa khớp mã {model}", "Cần kiểm tra modelCode", brand]
    if len(items) > 1:
        # Samsung KR có các trang nhóm. Không suy ra SKU từ vị trí đầu trong JSON-LD.
        raw_prices = [Decimal(str(o["price_raw"])) for o in prices if o.get("price_raw") is not None]
        units = {o.get("currency") for o in prices}
        label = "Nhiều giá, chưa chọn SKU"
        if raw_prices and len(units) == 1:
            unit = next(iter(units))
            label = f"{money(min(raw_prices), unit)} – {money(max(raw_prices), unit)}\nChưa xác định SKU mặc định"
        names = list(dict.fromkeys(tidy(p.get("product_name_raw")).split("|")[-1] for p in items))
        return [f"{len(items)} biến thể / " + ", ".join(names[:2]), label, brand]
    item = items[0] if items else {}
    name = tidy(item.get("variant_name_raw") or item.get("product_name_raw"))
    if len(prices) == 1:
        price = prices[0]
        state = str(price.get("availability_raw") or "").rsplit("/", 1)[-1]
        label = money(price.get("price_raw"), price.get("currency")) + "\n" + STATUS.get(state, state or "UNKNOWN")
    elif prices:
        label = f"{len(prices)} giá, cần kiểm tra"
    else:
        label = "Chưa đọc được giá / UNKNOWN"
        raw = read_body(db, rid)
        if not name:
            h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", raw, re.S | re.I)
            if h1:
                name = "HTML H1 / " + tidy(re.sub("<[^>]*>", " ", h1[1]))
        if source.startswith("apple_"):
            ranges = price_ranges(raw)
            if ranges:
                label = "Thiếu giá lẻ / UNKNOWN\nHTML " + " và ".join(ranges)
        elif source == "samsung_kr" and "/all-smartphones/" in url:
            label = "Trang danh mục / không có giá lẻ"
    return [name or "Chưa đọc được tên", label, brand]


def catalog_data(cutoff):
    sources = json.loads(CATALOG.read_text(encoding="utf-8"))["sources"]
    check(set(sources) == set(SOURCES), "Cần kiểm tra lại danh sách nguồn")
    members, outside, snapshots, seen = [[] for _ in PEOPLE], [], [], set()
    offset = 0
    for source in SOURCES:
        src = sources[source]
        market, entries = src["market"], src["urls"]
        path = database(source, cutoff)
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            requests = {}
            for rid, url, status in db.execute(
                    "SELECT request_id, product_url, http_status FROM requests ORDER BY observed_at_utc, request_id"):
                requests[url] = rid, status
            products, observations = defaultdict(list), defaultdict(list)
            for table, dest in [("products", products), ("observations", observations)]:
                for rid, payload in db.execute(f"SELECT request_id, payload_json FROM {table} ORDER BY rowid"):
                    dest[rid].append(json.loads(payload))
            snapshots.append([source, market, path.parent.name, len(entries)])
            for entry in entries:
                url, kind = entry["url"], entry["category"]
                check(url not in seen and url.startswith("https://") and '"' not in url, f"URL trùng hoặc sai: {url}")
                check(url in requests, f"{source} thiếu URL ngày {path.parent.name}: {url}")
                seen.add(url)
                if kind != "smartphone":
                    check(kind == "laptop" or (source == "tiki" and kind == "unknown" and "man-hinh" in url), url)
                    why = ("Laptop ngoài phạm vi điện thoại" if kind == "laptop"
                           else "Màn hình Tiki mang nhãn unknown")
                    outside.append([len(outside) + 1, source, market, kind, url, why])
                    continue
                name, price, brand = reference(db, source, url, requests[url], products, observations)
                rows = members[offset % len(PEOPLE)]
                # Giữ phần dư giữa các nguồn để người nhận 9 FPT chỉ nhận 8 Hoàng Hà.
                rows.append([len(rows) + 1, False, PRIORITIES[int(market != "VN")], source, market, url,
                             name, price, None, brand or None] + [None] * 14)
                offset += 1
    check(len(seen) == 580 and len(outside) == 185, "Danh mục thay đổi, cần đối chiếu lại phạm vi")
    check(Counter(x[3] for x in outside) == {"laptop": 181, "unknown": 4}, "Sai ngoại lệ")
    check(list(map(len, members)) == [99, 99, 99, 98], "Lệch phân công")
    for rows in members:
        check([r[2] for r in rows] == [PRIORITIES[0]] * 69 + [PRIORITIES[1]] * (len(rows) - 69), "Ưu tiên VN")
    for src in SOURCES:
        counts = [sum(r[3] == src for r in owner) for owner in members]
        check(max(counts) - min(counts) <= 1, f"Lệch nguồn {src}")
    return dict(people=PEOPLE, sheets=TABS, headers=HEADERS, dropdowns=DROPS, members=members,
                outside=outside, snapshots=snapshots, cutoff=cutoff.strftime("%d/%m/%Y"))


# Node chỉ dựng bảng trong thư mục tạm. Hợp đồng đọc SQLite ở phần Python phía trên.
BUILDER = r'''
import fs from "node:fs/promises";
import {Workbook, SpreadsheetFile, FileBlob} from "@oai/artifact-tool";
process.on("uncaughtException",err=>{console.error(err.stack?.slice(0,1800)??err);process.exit(1);});

const d=JSON.parse(await fs.readFile("input.json","utf8"));
const wb=Workbook.create({defaultFont:"Helvetica Neue"});
const tabs=d.sheets.map(n=>wb.worksheets.add(n));
const [summary,guide,...rest]=tabs, excluded=rest[4];
const navy="#143451", blue="#185486", ink="#13314B", teal="#086759", amber="#924708";
const pale="#EDF3FA", mint="#E0F3EB", cream="#FFF0D9", white="#FFFFFF", muted="#486078";
const cell=(s,a)=>s.getRange(a);
const set=(s,a,v)=>{cell(s,a).values=[[v]];};
const calc=(s,a,f)=>{cell(s,a).formulas=[["="+f]];};
const band=(s,a,fill,text=ink,bold=false,align="left")=>{
    let f=cell(s,a).format;
    f.fill=fill;
    f.font={name:"Helvetica Neue",size:10,color:text,bold};
    f.horizontalAlignment=align; f.verticalAlignment="center";
};
const height=(s,num,h)=>cell(s,"A"+num).format.rowHeightPx=h;
function base(s,last,widths) {
    s.showGridLines=false;
    let a=cell(s,"A1:"+last);
    a.format.font={name:"Helvetica Neue",size:10,color:ink};
    a.format.verticalAlignment="center";
    a.format.rowHeightPx=27;
    widths.forEach((w,i)=>{s.getCell(0,i).format.columnWidthPx=w;});
}
function heading(s,last,text) {
    cell(s,"A1").format.columnWidth=2; height(s,1,10);
    set(s,"B2",text);
    cell(s,"B2").format.font={name:"Helvetica Neue",size:14,bold:true,color:navy};
    cell(s,"B2:"+last+"2").format.borders={bottom:{style:"thin",color:"#9EBAD2"}};
    height(s,2,38); height(s,3,23);height(s,4,8);
    set(s,"B3",s.name);cell(s,"B3").format.font.color=muted;
}
function section(s,n,col,title,fill=navy) {
    set(s,"A"+n,"x");cell(s,"A"+n).format.font.color="#BACDD9";
    band(s,"B"+n+":"+col+n,fill,white,true);
    set(s,"B"+n,title);height(s,n,31);
}
function header(s,ref,items,fill=pale) {
    const r=cell(s,ref);r.values=[items];band(s,ref,fill,navy,true,"center");
    r.format.wrapText=true;
}
function total(s,n,until) {
    const ref="B"+n+":"+until+n;
    band(s,ref,"#D9E9F5",navy,true,"right");
    cell(s,"B"+n).format.horizontalAlignment="left";
    cell(s,ref).format.borders={top:{style:"thin",color:"#92ADC7"}};
    set(s,"B"+n,"TỔNG CỘNG");height(s,n,30);
}
function table(s,last,n,name) {
    const t=s.tables.add("A1:"+last+n,true,name);
    t.style="TableStyleLight1";t.showBandedRows=false;t.showBandedColumns=false;t.showFilterButton=true;
    s.freezePanes.freezeRows(1);s.freezePanes.freezeColumns(2);
    const h=cell(s,"A1:"+last+"1");
    h.format.wrapText=true;
    h.format.borders={insideVertical:{style:"thin",color:white}};
    height(s,1,47);
}
function linkColumn(s,col,links) {
    const r=cell(s,col+"2:"+col+(links.length+1));
    r.formulas=links.map(url=>['=HYPERLINK("'+url+'","'+url+'")']);
    r.format.font={name:"Helvetica Neue",size:10,underline:"single",color:"#105D9A"};
    r.format.wrapText=true;
}
function zebra(s,n,from,to,shade) {
    for(let row=2;row<=n;row+=2)cell(s,from+row+":"+to+row).format.fill=shade;
}
function monitor(s,ref,formula,bg,fg) {
    cell(s,ref).conditionalFormats.addCustom("="+formula,{fill:bg,font:{bold:true,color:fg}});
}

for (const [idx,rows] of d.members.entries()) {
    const s=rest[idx], n=rows.length+1;
    base(s,"X"+n,[56,91,123,115,115,322,247,238,226,127,225,115,162,202,167,190,160,300,182,225,247,188,244,335]);
    const data=rows.map(row=>row.map((x,i)=>i===5?null:x));
    cell(s,"A1:X"+n).values=[d.headers,...data];
    table(s,"X",n,"Assignments"+(idx+1));
    for (const [a,b,bg,shade,alternate] of [
        ["A","H",navy,"#F3F7FB","#E8F0F9"],["I","R",teal,"#FCFFFD","#EBF7F1"],["S","X",amber,"#FFFEFA","#FFF4E3"]]) {
        band(s,a+"1:"+b+"1",bg,white,true,"center");
        cell(s,a+"2:"+b+n).format.fill=shade;
        zebra(s,n,a,b,alternate);
    }
    cell(s,"A2:X"+n).format.wrapText=true;
    cell(s,"A2:X"+n).format.rowHeightPx=63;
    for (const k of ["B","C","E","L","Q","S","W"])cell(s,k+"2:"+k+n).format.horizontalAlignment="center";
    for (const k of ["A","M","N","T"])cell(s,k+"2:"+k+n).format.horizontalAlignment="right";
    for (const k of ["K","P"])cell(s,k+"2:"+k+n).setNumberFormat("@");
    for (const k of ["M","N"])cell(s,k+"2:"+k+n).setNumberFormat("0");
    cell(s,"T2:T70").setNumberFormat("#,##0");
    rows.forEach((r,i)=>{
        if(r[4]==="US")cell(s,"T"+(i+2)).setNumberFormat("#,##0.00");
        if(r[4]==="KR")cell(s,"T"+(i+2)).setNumberFormat("#,##0");
        if(r[5].length>115 || r[6].length>78 || r[7].length>72)height(s,i+2,88);
    });
    cell(s,"C2:C70").format.font.color=blue;
    cell(s,"C71:C"+n).format.font.color="#63458A";
    cell(s,"A71:X71").format.borders={top:{style:"medium",color:"#788CAD"}};
    linkColumn(s,"F",rows.map(r=>r[5]));
    for (const [k,values] of Object.entries(d.dropdowns)){
        cell(s,k+"2:"+k+n).dataValidation={rule:{type:"list",values}};
    }
    for(const k of ["M","N","T"]) {
        s.dataValidations.add({range:k+"2:"+k+n,
              rule:{type:k==="T"?"decimal":"whole",operator:"greaterThan",formula1:0}});
    }
    monitor(s,"B2:B"+n,"$B2=TRUE","#BAEED7","#095841");
    monitor(s,"W2:W"+n,'AND($B2=TRUE,$W2="")',"#FFF2AA","#7A4706");
    monitor(s,"W2:W"+n,'AND($W2<>"",$W2<>"DUNG")',"#FCDDD2","#882818");
}
{
    const s=excluded,n=d.outside.length+1;
    base(s,"F"+n,[65,145,128,141,475,310]);
    cell(s,"A1:F"+n).values=[["STT","Nguon","Thi_Truong","Danh_Muc","URL_San_Pham","Ly_Do_Khong_Gan_Nhan"],
      ...d.outside.map(r=>[...r.slice(0,4),null,r[5]])];
    table(s,"F",n,"OutsideScope");
    band(s,"A1:F1",navy,white,true,"center");
    cell(s,"A2:F"+n).format.rowHeightPx=49;
    zebra(s,n,"A","F",pale);
    cell(s,"F2:F"+n).format.wrapText=true;
    cell(s,"C2:C"+n).format.horizontalAlignment="center";
    d.outside.forEach((r,i)=>{if(r[4].length>112)height(s,i+2,71);});
    linkColumn(s,"E",d.outside.map(r=>r[4]));
    monitor(s,"D2:D"+n,'$D2="unknown"',cream,amber);
}

base(summary,"I37",[16,197,116,117,121,119,117,117,129]);
heading(summary,"I","Tiến độ gán nhãn điện thoại của Nhóm 9");
set(summary,"F3","Dữ liệu đến ngày "+d.cutoff+" theo giờ Việt Nam");
cell(summary,"F3").format.font.color=muted;
band(summary,"B5:I5",mint,teal,true);
set(summary,"B5","Google Sheets   Chọn vùng dữ liệu cột B trên từng tab thành viên (B2:B100, riêng Mạnh B2:B99) → Chèn → Hộp kiểm.");
height(summary,5,34);height(summary,6,10);
section(summary,7,"I","01    Phân công và tiến độ");
header(summary,"B8:I8",["Thành viên","MSSV","Tab","Việt Nam","Quốc tế","Số link","Đã làm","% Hoàn thành"]);
height(summary,8,31);
section(summary,15,"I","02    Kết quả kiểm tra parser",teal);
header(summary,"B16:I16",["Thành viên","Đúng","Sai giá","Sai trạng thái","Thiếu cấu hình","Cần họp","Cần xem lại","Đã tích, thiếu cờ"],mint);
height(summary,16,43);
section(summary,23,"I","03    Số link điện thoại theo nguồn");
header(summary,"B24:I24",["Nguồn","Thị trường","Khôi","Đôn","Khanh","Mạnh","Tổng link","Ngày SQLite"]);
height(summary,24,32);
for (const [a,b] of [[9,12],[17,20],[25,32]]){
    for (let r=a;r<=b;r+=2)cell(summary,"B"+r+":I"+r).format.fill="#F2F7FB";
}
for (const [idx,[tab,name,id]] of d.people.entries()){
    const r=9+idx,t=17+idx,n=1+d.members[idx].length, col=String.fromCharCode(68+idx);
    const range=k=>"'"+tab+"'!$"+k+"$2:$"+k+"$"+n;
    cell(summary,"B"+r+":D"+r).values=[[name,id,tab]];
    calc(summary,"E"+r,'COUNTIF('+range("C")+',"1_VN_CHINH")');
    calc(summary,"F"+r,'COUNTIF('+range("C")+',"2_QUOC_TE")');
    calc(summary,"G"+r,'COUNTA('+range("F")+')');
    calc(summary,"H"+r,'COUNTIF('+range("B")+',TRUE)');
    calc(summary,"I"+r,'IF(G'+r+'=0,"n.a.",H'+r+'/G'+r+')');
    calc(summary,"B"+t,'B'+r);
    d.dropdowns.W.forEach((flag,i)=>calc(summary,String.fromCharCode(67+i)+t,
                        'COUNTIF('+range("W")+',"'+flag+'")'));
    calc(summary,"H"+t,'SUM(D'+t+':G'+t+')');
    calc(summary,"I"+t,'H'+r+'-COUNTIFS('+range("B")+',TRUE,'+range("W")+',"<>"'+')');
    d.snapshots.forEach(([source,market,date],j)=>{
        const row=25+j;
        if(idx===0){
            cell(summary,'B'+row+':C'+row).values=[[source,market]];
            set(summary,"I"+row,new Date(date+"T00:00:00Z"));
            calc(summary,"H"+row,"SUM(D"+row+":G"+row+")");
        }
        calc(summary,col+row,"COUNTIF("+range("D")+",$B"+row+")");
    });
}
for (const [r,cols,n] of [[13,"EFGH",4],[21,"CDEFGHI",4],[33,"DEFGH",8]]) {
    total(summary,r,"I");
    for(const c of cols)calc(summary,c+r,"SUM("+c+(r-n)+":"+c+(r-1)+")");
}
calc(summary,"I13",'IF(G13=0,"n.a.",H13/G13)');
cell(summary,"C9:D12").format.horizontalAlignment="center";
cell(summary,"C25:C32").format.horizontalAlignment="center";
cell(summary,"I9:I13").setNumberFormat("0.0%");
cell(summary,"I25:I32").setNumberFormat("dd/mm/yyyy");
for (const ref of ["E9:I12","C17:I20","D25:I32"])cell(summary,ref).format.horizontalAlignment="right";
monitor(summary,"H17:I20","H17>0",cream,amber);
monitor(summary,"I9:I12","I9=1",mint,teal);
for(const n of [14,22,34])height(summary,n,13);
set(summary,"B35","Bảng 02 cộng các lỗi và ca cần họp vào cột H. Cột I đếm những dòng đã tích nhưng chưa chọn kết quả ở W.");
set(summary,"B36","Chỉ gán nhãn điện thoại. Laptop và màn hình nằm ở tab 5_Ngoai_Pham_Vi_Laptop.");
for(const k of ["B35","B36"])cell(summary,k).format.font.color=muted;

base(guide,"G41",[16,219,225,192,156,224,240]);
heading(guide,"G","Gán nhãn một trang điện thoại");
set(guide,"E3","Bản đối chiếu ngày "+d.cutoff);
cell(guide,"E3").format.font.color=muted;
section(guide,5,"G","Bốn bước cho mỗi link");
for(const [i,[label,body]] of [
 ["1. Mở trang","Mở tab của mình và bấm URL ở F. Làm nhóm Việt Nam trước. Kiểm tra đúng thị trường, màu, dung lượng và người bán mặc định."],
 ["2. Điền cấu hình","Điền I–R theo trang đang xem. Đọc cả nút chọn, tên và SKU. Ghi các tùy chọn khác vào R, không tạo thêm dòng."],
 ["3. Xác nhận giá","Điền S–V. Ghi giá trả thẳng cho đúng bản mặc định. Để trống nếu thiếu giá lẻ. Đừng lấy giá trả góp, thu cũ hay hàng gợi ý."],
 ["4. Đối chiếu và tích","So với G–H, chọn W, ghi lý do và ngày xem ở X rồi mới tích B. Nếu trang đã đổi, chọn CAN_HOP_NHOM và xin HTML ngày thu."],
].entries()) {
    const r=6+i;
    band(guide,"B"+r+":G"+r,i%2?white:pale,ink);
    set(guide,"B"+r,label);cell(guide,"B"+r).format.font.bold=true;
    set(guide,"C"+r,body);height(guide,r,36);
}
height(guide,10,11);
section(guide,11,"G","Quy ước nhập liệu theo cột",teal);
header(guide,"B12:G12",["Cột trên tab cá nhân","Cách điền","Ví dụ đúng","Tránh ghi","Cần kiểm tra","Nếu chưa xác định"],mint);
const rules=[
 ["A–F   Thông tin link","Giữ nguyên dữ liệu. Chỉ tích B sau khi đối chiếu.","1_VN_CHINH trước","Đổi URL hoặc thứ tự riêng cột B","Giữ spid và modelCode.","Ghi tình trạng trang ở X."],
 ["G–H   Parser đọc được","Tham khảo dữ liệu crawler vào ngày ở bảng tiến độ.","Giá và trạng thái được ghi riêng trong một ô","Chép G, H làm nhãn","HTML H1 hoặc khoảng giá là thông tin bổ sung từ HTML.","Nếu trang đổi giá, kiểm tra bản lưu cùng ngày."],
 ["I   Loại trang","Xem trang có nút chọn cấu hình hay chỉ có một cấu hình.","SINGLE_VARIANT cho một bản","Xếp trang có màu để chọn vào bản đơn","Có nút chọn RAM, bộ nhớ hoặc màu thì chọn MULTI_VARIANT_PAGE.","Phân biệt trang danh mục, chuyển hướng và sản phẩm ngừng bán."],
 ["J   Hãng sản xuất","Sửa gợi ý nếu sai. Dùng tên hãng trên máy.","Apple","FPT Shop","Phân biệt hãng và nơi bán.","Để trống khi chưa rõ."],
 ["K   Model chuẩn","Dùng chữ thường, gạch nối. Giữ Pro, Plus, Ultra, 4G hoặc 5G nếu có.","xiaomi-redmi-note-15-pro-5g","redmi-note-15-pro nếu đã biết 5G","Bỏ màu và dung lượng khỏi tên model.","Tra bảng thông số trước khi tách bản 4G hoặc 5G."],
 ["L   Mạng","Chọn mạng của đúng phiên bản.","4G hoặc 5G","Tự suy 4G khi thiếu chữ 5G","Tìm mục hỗ trợ mạng.","Chọn KHONG_RO."],
 ["M   RAM (GB)","Nhập số GB RAM vật lý.","12","12GB hoặc RAM mở rộng","Không lấy dung lượng bộ nhớ trong.","Để trống."],
 ["N   Dung lượng (GB)","Đổi 1 TB thành 1024 GB.","1024","1TB hoặc 1000","Ghi cấu hình mặc định, không ghi tất cả.","Để trống."],
 ["O   Màu mặc định","Giữ chính tả theo trang.","Tím Oải Hương","Mọi màu đang bán","Dựa vào ô màu đang được chọn.","Để trống nếu không có chỉ báo."],
 ["P   SKU trên trang","Chép đúng mã, giữ các số 0 đầu.","00921654","921654","Dùng mã đúng cấu hình.","Không lấy số thứ tự làm mã."],
 ["Q   Nhiều biến thể","Chọn CO khi có thể chuyển bản ngay trong trang.","CO khi có nút chọn màu","CO chỉ vì có sản phẩm liên quan","Đồng nhất với cột I.","Để trống nếu không mở được."],
 ["R   Các bản khác","Ghi những lựa chọn thực sự nhìn thấy.","512 GB, 1 TB, màu đen","Ghép mọi màu với mọi dung lượng","Không tính thẻ gợi ý ngoài sản phẩm.","Để trống nếu Q là KHONG."],
 ["S   Tình trạng","Chọn theo vùng mua hàng của cấu hình hiện tại.","OUT_OF_STOCK khi đã hết","IN_STOCK chỉ vì còn giá","Phân biệt đặt trước và ngừng bán.","Chọn UNKNOWN nếu chưa rõ."],
 ["T   Giá thường","Chỉ nhập số. VN dùng VND, US dùng USD, KR dùng KRW.","28490000 hoặc 499,99","28.490.000đ dạng văn bản","Dùng dấu thập phân theo cài đặt bảng tính. Giữ giá còn hiển thị khi hết hàng, ghi đúng S.","Để trống nếu không có giá xác nhận. Không nhập 0."],
 ["U   Bẫy giá","Đánh dấu loại giá dễ gây nhầm.","CHI_CO_KHOANG_GIA","Lấy giá thấp nhất của nhiều bản","Chọn NHIEU_BAY nếu có từ hai bẫy.","Nêu chi tiết ở X."],
 ["V   Kiểu ảnh","Xem ảnh có đổi theo màu được chọn hay không.","ANH_THEO_MAU","Tính cả ảnh phụ kiện","Ảnh chung dùng ANH_CHUNG_MODEL.","Không có ảnh dùng KHONG_CO_ANH."],
 ["W   Parser đúng không","Chọn một kết quả chính. Ghi lỗi khác ở X.","SAI_GIA khi so đúng bản và ngày","Kết luận sai vì giá vừa đổi","Thiếu màu hoặc GB dùng THIEU_CAU_HINH.","Chưa đủ bằng chứng dùng CAN_HOP_NHOM."],
 ["X   Ghi chú","Ghi thời điểm, thao tác chọn và dấu hiệu sai.","25/12, màu đen, giá thấp là thu cũ","Sai mà không mô tả","Nếu khác ngày, cần đối chiếu HTML cũ.","Ghi rõ thông tin cần hỏi nhóm."],
];
cell(guide,"B13:G30").values=rules;
cell(guide,"B13:G30").format.wrapText=true;
cell(guide,"B13:G30").format.rowHeightPx=77;
for(let r=13;r<=30;r+=2)cell(guide,"B"+r+":G"+r).format.fill="#EFF8F4";
cell(guide,"B13:B30").format.font.bold=true;
cell(guide,"D13:D30").format.font.color=teal;
cell(guide,"E13:E30").format.font.color="#974316";
height(guide,31,12);
section(guide,32,"G","Năm ví dụ từ HTML đã lưu năm 2026",amber);
header(guide,"B33:G33",["Nguồn và ngày thu","I   Loại trang và bản chọn","S   Trạng thái","T   Giá thường (VND)","U   Bẫy giá","W và X   Kết quả, bằng chứng"],cream);
height(guide,33,45);
const examples=[
 ["CellphoneS 14/12\nHONOR 400 5G","MULTI_VARIANT_PAGE\n12 GB / 512 GB, Đen","OUT_OF_STOCK",11490000,"CO_GIA_THU_CU_TRA_GOP","DUNG về giá và trạng thái. Dù còn giá, không xếp hạng khi hết hàng."],
 ["FPT Shop 14/12\niPhone 17","MULTI_VARIANT_PAGE\n256 GB, Tím Oải Hương\nSKU 00921654","IN_STOCK",28490000,"CO_GIA_THU_CU_TRA_GOP","THIEU_CAU_HINH ở Silver P2. RSC có GB và màu. Bỏ 2.161.000đ/tháng."],
 ["Hoàng Hà 14/12\nOPPO Find X9","DISCONTINUED_NO_PRICE\n12 GB / 256 GB","DISCONTINUED",null,"CO_GIA_GOI_Y_DE_NHAM","DUNG ở P2. Khung mua ghi ngừng kinh doanh. 25 số tiền trong thẻ gợi ý không thuộc máy này."],
 ["CellphoneS 29/11\nHONOR 600S 5G","MULTI_VARIANT_PAGE\n6 GB / 128 GB, Đen","IN_STOCK",7990000,"LAN_SAN_PHAM_KHAC","CAN_HOP_NHOM. ASUS 19.370.000đ nằm cùng HTML nhưng có offers.url khác."],
 ["Apple US 14/12\niPhone 16","MULTI_VARIANT_PAGE\nChưa gắn SKU cụ thể","UNKNOWN",null,"CHI_CO_KHOANG_GIA","CAN_HOP_NHOM. AggregateOffer từ 799 đến 829 USD. Không suy giá cho từng dung lượng."],
];
cell(guide,"B34:G38").values=examples;
cell(guide,"B34:G38").format.wrapText=true;
cell(guide,"B34:G38").format.rowHeightPx=94;
for(const r of [34,36,38])cell(guide,"B"+r+":G"+r).format.fill="#FFFAEF";
cell(guide,"B34:B38").format.font.bold=true;
cell(guide,"E34:E38").setNumberFormat("#,##0");
cell(guide,"E34:E38").format.horizontalAlignment="right";
cell(guide,"F34:F38").format.horizontalAlignment="center";
height(guide,39,9);
set(guide,"B40","G và H lấy từ products và observations trong SQLite mới nhất của từng nguồn. Với Samsung KR, dùng modelCode nếu khớp duy nhất.");
set(guide,"B41","Các ví dụ dùng ngày thu riêng. Nếu cần đo độ chính xác độc lập, hãy ẩn G–H, J và gán nhãn trước khi xem kết quả máy đọc.");
for (const k of ["B40","B41"])cell(guide,k).format.font.color=muted;
guide.freezePanes.freezeRows(3);
wb.worksheets.setActiveWorksheet(summary.name);
wb.recalculate();
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await xlsx.save("labels.xlsx");

const check=await SpreadsheetFile.importXlsx(await FileBlob.load("labels.xlsx"));
const overview=check.worksheets.getItem(summary.name);
const formulaErrors=await check.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:8}});
const dashboard=await check.inspect({kind:"table",sheetId:summary.name,range:"B8:I13",include:"values,formulas",tableMaxRows:6,tableMaxCols:8,maxChars:1500});
if (process.env.LABEL_PREVIEWS) {
    const loc=process.env.LABEL_PREVIEWS;
    await fs.writeFile(loc+"/checks.log",dashboard.ndjson+"\n"+formulaErrors.ndjson);
    const views=[[0,"A1:I36"],[1,"A1:G12"],[1,"A13:G30"],[1,"A31:G41"],
      ...[2,3,4,5].flatMap(i=>[[i,"A1:H6"],[i,"I1:R3"],[i,"S1:X3"]]),[6,"A1:F5"],[6,"A182:F186"],[2,"A94:H100"],[3,"A51:H69"]];
    for(const [i,area] of views){
        const pic=await check.render({sheetName:d.sheets[i],range:area,scale:1.04,format:"png"});
        await fs.writeFile(loc+"/"+i+"-"+area.replace(":","-")+".png",new Uint8Array(await pic.arrayBuffer()));
    }
}
// Test edits stay in memory. The saved file always starts at zero progress.
const first=check.worksheets.getItem(d.people[0][0]);
const last=check.worksheets.getItem(d.people[3][0]);
const expect=(a,x)=>{
    const v=cell(overview,a).values[0][0];
    if(typeof v!=="number"||Math.abs(v-x)>1e-9)throw Error(a+" cần "+x+", nhận "+v);
};
check.recalculate();
expect("G13",395); expect("H13",0); expect("H33",395);
set(first,"B2",true); set(first,"W2","SAI_GIA"); set(last,"B99",true); set(last,"W99","CAN_HOP_NHOM");
check.recalculate();
expect("H13",2);expect("I13",2/395);expect("D17",1);expect("G20",1);expect("H21",2);
set(last,"W99",null); check.recalculate();
expect("I20",1);expect("H21",1);
console.log("Đã thử thay đổi tích chọn, tỷ lệ hoàn thành, cờ lỗi và ca cần họp trên bản trong bộ nhớ.");
'''


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def verify(path, data):
    with ZipFile(path) as z:
        check(z.testzip() is None, "Gói XLSX bị lỗi CRC")
        trees = {n: ET.fromstring(z.read(n)) for n in z.namelist() if n.endswith((".xml", ".rels"))}
        names = [t.get("name") for t in trees["xl/workbook.xml"].iter(NS + "sheet")]
        check(names == TABS, "Sai tên hoặc thứ tự tab")
        strings = ["".join(t.itertext()) for t in trees.get("xl/sharedStrings.xml", [])]
        filters = Counter()
        for name, tree in trees.items():
            if name.startswith("xl/tables/"):
                for tag in tree.iter(NS + "autoFilter"):
                    filters[tag.get("ref")] += 1
        check(filters == {"A1:X100": 3, "A1:X99": 1, "A1:F186": 1}, f"Sai bộ lọc {filters}")
        urls = []
        for i, name in enumerate(TABS):
            sheet = trees[f"xl/worksheets/sheet{i+1}.xml"]
            cells = {c.get("r"): c for c in sheet.iter(NS + "c")}
            def value(address):
                node = cells[address]
                v = node.findtext(NS + "v")
                return strings[int(v)] if node.get("t") == "s" else v
            for pos, c in cells.items():
                check(c.get("t") != "e", f"{name} {pos} có lỗi tính toán")
                f = c.findtext(NS + "f")
                if f:
                    check("#REF!" not in f and value(pos) is not None, f"Công thức lỗi ở {name} {pos}")
            if i == 0:
                for a, v in {"E13": 276, "F13": 119, "G13": 395, "H13": 0,
                             "I13": 0, "H21": 0, "I21": 0, "H33": 395}.items():
                    check(float(value(a)) == v and cells[a].findtext(NS+"f"), f"Sai tổng {a}")
                for j, group in enumerate(data["members"]):
                    counts = Counter(r[3] for r in group)
                    for k, source in enumerate(SOURCES):
                        check(int(value(chr(68 + j) + str(25 + k))) == counts[source], "Sai số link theo nguồn")
                continue
            if i == 1:
                continue
            pane = sheet.find(".//" + NS + "pane")
            check(pane is not None and pane.get("state") == "frozen" and pane.get("topLeftCell") == "C2", name)
            if i < 6:
                rows, col, idx = data["members"][i-2], "F", 5
                check([value(chr(65+j)+"1") for j in range(24)] == HEADERS, name + " sai tiêu đề")
                dv = {t.get("sqref"): t for t in sheet.iter(NS + "dataValidation")}
                for c, options in DROPS.items():
                    rule = dv[f"{c}2:{c}{len(rows)+1}"]
                    check(rule.get("type") == "list" and
                          rule.findtext(NS + "formula1").strip('"').split(",") == options, f"{name} {c}")
                for j, row in enumerate(rows, 2):
                    check(cells[f"B{j}"].get("t") == "b" and value(f"B{j}") == "0", "Sai kiểu tick")
                    for a in ("C", "D", "E", "G", "H", "J"):
                        expected = row[ord(a)-65]
                        if expected:
                            check(value(f"{a}{j}") == expected, f"{name} {a}{j}")
            else:
                rows, col, idx = data["outside"], "E", 4
            for n, row in enumerate(rows, 2):
                addr = col+str(n)
                link = row[idx]
                check(value(addr) == link and cells[addr].findtext(NS + "f") ==
                      f'HYPERLINK("{link}","{link}")', f"Sai URL {name} {addr}")
                urls.append(link)
        check(len(urls) == len(set(urls)) == 580, "Thiếu hoặc trùng link")
        print(f"Đã xác minh {len(trees)} phần XML/quan hệ, 7 tab, 580 URL, dropdown và bộ lọc.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date())
    parser.add_argument("--output", type=Path, default=DEST)
    parser.add_argument("--preview-dir", type=Path, help="Thư mục ngoài data/ để lưu ảnh kiểm tra nếu cần")
    args = parser.parse_args()
    out = args.output.expanduser().resolve()
    check(out.suffix.lower() == ".xlsx" and not out.is_relative_to(DATA.resolve()), "Đích phải là .xlsx ngoài data/")
    check(not out.exists(), f"Đã có {out}. Dùng --output với tên mới để bảo toàn nhãn.")
    bundle = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node"
    node = Path(os.getenv("LABEL_NODE", str(bundle/"bin/node")))
    modules = Path(os.getenv("LABEL_NODE_MODULES", str(bundle/"node_modules"))).expanduser().resolve()
    check(node.is_file() and (modules/"@oai/artifact-tool").is_dir(),
          "Cần Node và @oai/artifact-tool. Xem LABEL_NODE, LABEL_NODE_MODULES ở đầu script.")
    data = catalog_data(args.as_of)
    print("Ngày SQLite", {r[0]: r[2] for r in data["snapshots"]}, flush=True)
    env = os.environ.copy()
    env.pop("LABEL_PREVIEWS", None)
    if args.preview_dir:
        folder = args.preview_dir.expanduser().resolve()
        check(not folder.is_relative_to(DATA.resolve()), "Không ghi ảnh vào data/")
        folder.mkdir(parents=True, exist_ok=True)
        env["LABEL_PREVIEWS"] = str(folder)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".gan-nhan-", dir=out.parent) as folder:
        stage = Path(folder)
        (stage/"node_modules").symlink_to(modules, target_is_directory=True)
        (stage/"input.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (stage/"builder.mjs").write_text(BUILDER, encoding="utf-8")
        subprocess.run([str(node.resolve()), "builder.mjs"], cwd=stage, env=env, check=True)
        verify(stage/"labels.xlsx", data)
        # Liên kết cùng ổ đĩa để công bố một lần và không thể ghi đè file đã điền.
        os.link(stage/"labels.xlsx", out)
    print("Đã lưu", out)


if __name__ == "__main__":
    main()

