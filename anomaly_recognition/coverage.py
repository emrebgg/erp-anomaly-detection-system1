"""Public, dataset-specific detection scope; no unsupported all-anomaly claim."""


def capability_scope():
    def row(key, name, status, method, fields, limitation):
        return {"id": key, "name": name, "status": status, "method": method,
                "required_fields": fields, "limitation": limitation}
    return {
        "scope": "System 1: kaynak kayıt tutarlılığı, satın alma süreci ve istatistiksel inceleme",
        "all_anomalies_guaranteed": False,
        "domains": [
            {"id": "procurement", "name": "Satın alma · Purchase-to-Pay", "source": "BPI Challenge 2019",
             "rows": [
                 row("ordering", "Süreç türüne aykırı fatura / kapatma sırası", "supported", "Süreç türüne göre açık koşullar ve olay kanıtları",
                     ["item_category", "goods_receipt_required", "activity", "timestamp", "event_id"],
                     "Tekil, kesin zamanlı olaylarda gözlenen sapma; eşzamanlı, tekrarlı veya bozuk izler incelemeye ayrılır."),
                 row("input_coverage", "Boş iz, bilinmeyen süreç, bozuk alan ve belirsiz saat dilimi", "supported", "Girdi yeterliliği ve çekim kapsamı",
                     ["item_category", "goods_receipt_required", "activity", "timestamp"],
                     "Kapsam sorunu normal işlem olarak değerlendirilmez; veri sorunu iş süreci ihlali değildir."),
                 row("missing_history", "Mal kabulü / fatura kaydı izde görünmüyor", "review_only", "Eksik kayıt bulgusu, açık geçmiş belirsizliği",
                     ["activity", "history_completeness"], "Kaynak bütün ERP geçmişini veya kayıtlar arası eşleşmeyi garanti etmez."),
                 row("local_sequences", "Seyrek olay geçişi / eğitimde görülmeyen olay grubu", "review_only", "TRAIN öğrenimli birinci/ikinci derece geçişler, yerel maksimum ve kuyruk ortalaması",
                     ["item_category", "activity", "timestamp"], "Seyreklik, hata veya hile doğrulaması değildir; eşzamanlı olaylar tek grup olarak değerlendirilir."),
                 row("timing", "Olağandışı kısa / uzun işlem aralığı", "review_only", "TRAIN koşullu süre dağılımları ve VALIDATION inceleme eşiği",
                     ["activity", "timestamp"], "Sözleşme/SLA bilgisi olmadan gecikme hukuki veya ticari ihlal olarak doğrulanamaz."),
                 row("repeat_matching", "Tekrarlı fatura / mal kabulü eşleşmesi", "review_only", "Tekrar, iptal ve olası sıra belirsizliğini görünür kılma",
                     ["activity", "timestamp", "invoice_receipt_link"], "Kısmi teslimatlar ve dönemsel ödemeler geçerli olabilir; olaylar arası belge bağlantıları yoktur."),
                 row("duplicate_invoice", "Mükerrer fatura doğrulaması", "unavailable", "Fatura kimliği ve tutar eşleşmesi gerekir",
                     ["invoice_number", "vendor_tax_id", "invoice_amount", "invoice_date"], "Tekrarlanan Invoice Receipt olayı aynı faturanın ikinci kez kaydedildiğini kanıtlamaz."),
                 row("split_orders", "Onay limitinin altında bölünmüş sipariş", "unavailable", "Onay politikası ve ilgili sipariş grubu gerekir",
                     ["approval_limit", "approval_events", "requester", "order_amount", "business_purpose"], "Yayıncı BPI logu sipariş/fatura onay akışını içermez."),
                 row("vendor_risk", "Riskli satıcı / MASAK yaptırım kontrolü", "unavailable", "Yetkili risk verisi ile satıcı eşleştirmesi gerekir",
                     ["legal_vendor_identity", "risk_list", "effective_date"], "Anonim satıcı kimliğinden gerçek risk veya yaptırım çıkarılamaz."),
                 row("turkish_law", "VUK / KDV / MASAK işlem ihlali", "unavailable", "Ülke, tarih ve mevzuat maddesine uygun kural + işlem alanları gerekir",
                     ["jurisdiction", "tax_base", "vat_rate", "invoice_date", "payment_details"], "Bu yabancı şirket kaynağında Türk mevzuatına göre ihlal etiketi ve gerekli alanlar bulunmuyor."),
             ]},
            {"id": "sales", "name": "Satış siparişleri", "source": "SAP SALT",
             "rows": [
                 row("record_integrity", "Tekrarlanan anahtar / kalem ve çözülemeyen referans", "supported", "Tam sipariş paketi üzerinde ilişki ve anahtar kontrolleri",
                     ["salesdocument", "salesdocumentitem", "customer", "address"], "Yayınlanmış kaynakta yapısal hata bulunmadı; test sonuçları kontrollü bozulmalara aittir."),
                 row("sales_patterns", "Sipariş profili ve seyrek alan birlikteliği", "review_only", "Isolation Forest, benzer grup sapması ve kategorik ilişki modeli",
                     ["order_categories", "item_profile", "payment_terms", "delivery_terms"], "Farklılık inceleme adayıdır. Gerçek anomali etiketleri yoktur."),
                 row("sales_timing", "Satış kalemleri arasında olay süresi", "unavailable", "Gerçek olay zamanları gerekir",
                     ["independent_item_event_timestamp"], "SALT kalem zamanları başlıktan kopyalanmıştır; bağımsız süreç zamanı değildir."),
                 row("sales_financial", "İskonto, KDV, mükerrer fatura ve ödemesiz teslim", "unavailable", "Satış-fatura-teslimat-ödeme zinciri gerekir",
                     ["amount", "quantity", "discount", "vat", "invoice_id", "payment_events", "shipment_events"], "SALT sipariş görüntüsünde bu finansal işlem alanları ve olayları bulunmuyor."),
             ]},
        ],
        "measurement": {"real_precision": None, "real_recall": None,
                        "required": "Aday ve aday olmayan gerçek kayıtların bağımsız uzman etiketleri ve uzlaşma kararı",
                        "labels_scope": "process_or_record_anomaly"},
    }
