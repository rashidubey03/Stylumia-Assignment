import json
import re

def extract_json_data(html_content: str) -> dict:
    """
    Extracts the window.gbRawData JSON object from the raw HTML content of a SHEIN product page.
    """
    if not html_content:
        return None
    
    # Extract window.gbRawData using regex
    pattern = r'window\.gbRawData\s*=\s*(\{.*?\});?\s*\n'
    match = re.search(pattern, html_content, re.DOTALL)
    
    if not match:
        pattern_fallback = r'window\.gbRawData\s*=\s*(\{.*?\});?'
        match = re.search(pattern_fallback, html_content, re.DOTALL)
        
    if not match:
        return None
        
    try:
        raw_json_str = match.group(1).strip()
        return json.loads(raw_json_str)
    except Exception:
        return None

def normalize_url(url: str) -> str:
    """Prepend https: to protocol-relative URLs."""
    if not url:
        return ""
    if url.startswith("//"):
        return f"https:{url}"
    return url

def clean_desc_item(desc_item: dict) -> dict:
    """Extract clean key-value from description elements."""
    name = desc_item.get("attr_name", "").strip() or desc_item.get("attr_name_en", "").strip()
    value = desc_item.get("attr_value", "").strip() or desc_item.get("attr_value_en", "").strip()
    return {"name": name, "value": value}

def parse_product_details(raw_data: dict, url: str = None) -> dict:
    """
    Parses the raw window.gbRawData dictionary and returns a cleaned, structured schema
    of all relevant product details, variants, prices, and sizes.
    """
    if not raw_data or "modules" not in raw_data:
        return None
        
    modules = raw_data["modules"]
    p_info = modules.get("productInfo", {})
    price_info = modules.get("priceInfo", {})
    sale_attr = modules.get("saleAttr", {})
    
    # 1. Basic Product Info
    goods_id = p_info.get("goods_id", "")
    goods_sn = p_info.get("goods_sn", "")
    goods_name = p_info.get("goods_name", "")
    cate_name = p_info.get("cate_name", "")
    cate_ids = p_info.get("cateIds", "")
    main_image = normalize_url(p_info.get("goods_img", ""))
    
    # 2. Extract Additional Images
    images = []
    current_skc_img_info = p_info.get("currentSkcImgInfo", {})
    skc_images = current_skc_img_info.get("skcImages", [])
    if skc_images:
        images = [normalize_url(img) for img in skc_images]
    else:
        all_color_detail_images = p_info.get("allColorDetailImages", {})
        for k, v in all_color_detail_images.items():
            if isinstance(v, list):
                for img_item in v:
                    if isinstance(img_item, dict) and "goods_img" in img_item:
                        images.append(normalize_url(img_item["goods_img"]))
                    elif isinstance(img_item, str):
                        images.append(normalize_url(img_item))
    
    # De-duplicate images while keeping order
    seen = set()
    images = [img for img in images if not (img in seen or seen.add(img))]
    if main_image and main_image not in images:
        images.insert(0, main_image)

    # 3. Pricing
    sale_price_data = price_info.get("salePrice", {}) or {}
    retail_price_data = price_info.get("retailPrice", {}) or {}
    
    sale_amount = sale_price_data.get("amount", "")
    retail_amount = retail_price_data.get("amount", "")
    
    try:
        sale_amount = float(sale_amount) if sale_amount else None
    except ValueError:
        pass
        
    try:
        retail_amount = float(retail_amount) if retail_amount else None
    except ValueError:
        pass
        
    symbol = sale_price_data.get("amountWithSymbol", "$")
    currency = "USD"
    if "C$" in symbol or "CA$" in symbol:
        currency = "CAD"
    elif "£" in symbol:
        currency = "GBP"
    elif "€" in symbol:
        currency = "EUR"
    elif "A$" in symbol:
        currency = "AUD"
        
    price_details = {
        "currency": currency,
        "retail_price": retail_amount,
        "retail_price_formatted": retail_price_data.get("amountWithSymbol", ""),
        "sale_price": sale_amount,
        "sale_price_formatted": sale_price_data.get("amountWithSymbol", ""),
        "discount_percentage": int(price_info.get("discountValue", 0)) if price_info.get("discountValue") else 0
    }
    
    # 4. Stock and Sale Status
    is_on_sale = p_info.get("is_on_sale", "1") == "1"
    overall_stock = int(p_info.get("stock", 0))
    in_stock = is_on_sale and overall_stock > 0

    # 5. Product Specifications
    desc_info = p_info.get("productDescriptionInfo", {}) or {}
    product_details_list = desc_info.get("productDetails", []) or []
    complete_details_list = desc_info.get("completeProductDetails", []) or []
    
    specifications = {}
    for item in product_details_list + complete_details_list:
        if isinstance(item, dict):
            clean = clean_desc_item(item)
            if clean["name"] and clean["value"]:
                specifications[clean["name"]] = clean["value"]

    # 6. Size Chart / Measurements Mapping
    size_charts = {}
    size_info_module = sale_attr.get("sizeInfo", {}) or {}
    cm_sizes = size_info_module.get("sizeInfo", []) or []
    inch_sizes = size_info_module.get("sizeInfoInch", []) or []
    
    def clean_measurement_key(k: str) -> str:
        return k.strip()

    for item in cm_sizes:
        val_id = item.get("attr_value_id")
        if not val_id:
            continue
        size_charts[val_id] = {
            "cm": {clean_measurement_key(k): v.strip() for k, v in item.items() if k not in ["attr_id", "attr_name", "attr_value_id", "attr_value_name", "attr_value_name_en"]},
            "inch": {}
        }
        
    for item in inch_sizes:
        val_id = item.get("attr_value_id")
        if not val_id:
            continue
        if val_id not in size_charts:
            size_charts[val_id] = {"cm": {}, "inch": {}}
        size_charts[val_id]["inch"] = {clean_measurement_key(k): v.strip() for k, v in item.items() if k not in ["attr_id", "attr_name", "attr_value_id", "attr_value_name", "attr_value_name_en"]}

    # 7. Variants Parsing (sizes & stock)
    multi_level_attr = sale_attr.get("multiLevelSaleAttribute", {}) or {}
    sku_list = multi_level_attr.get("sku_list", []) or []
    
    variants = []
    for sku_item in sku_list:
        v_sku_code = sku_item.get("sku_code", "")
        v_stock = int(sku_item.get("stock", 0))
        
        v_price_data = sku_item.get("price", {}) or {}
        v_sale_amount = v_price_data.get("amount", sale_amount)
        try:
            v_sale_amount = float(v_sale_amount) if v_sale_amount else sale_amount
        except ValueError:
            v_sale_amount = sale_amount
            
        v_size_name = ""
        v_size_id = ""
        sku_sale_attrs = sku_item.get("sku_sale_attr", []) or []
        for attr in sku_sale_attrs:
            if attr.get("attr_name_en") == "Size" or attr.get("attr_name") == "Size":
                v_size_name = attr.get("attr_value_name_en", "") or attr.get("attr_value_name", "")
                v_size_id = attr.get("attr_value_id", "")
                break
                
        measurements = size_charts.get(v_size_id, {"cm": {}, "inch": {}})
        
        variants.append({
            "sku_code": v_sku_code,
            "size": v_size_name,
            "size_value_id": v_size_id,
            "stock": v_stock,
            "price": v_sale_amount,
            "measurements": measurements
        })

    return {
        "product_id": goods_id,
        "sku_code": goods_sn,
        "name": goods_name,
        "url": url or "",
        "category_name": cate_name,
        "category_ids": cate_ids,
        "main_image": main_image,
        "images": images,
        "price_info": price_details,
        "in_stock": in_stock,
        "stock_count": overall_stock,
        "specifications": specifications,
        "variants": variants
    }
