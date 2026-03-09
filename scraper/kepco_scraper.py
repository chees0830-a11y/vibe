import os
import sys
import time
import re
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

from config import TARGET_BUILDINGS

KEPCO_BASE_URL = "https://online.kepco.co.kr"
BILL_LIST_URL = f"{KEPCO_BASE_URL}/MYM022D00"   # 요금조회 건물 목록
BILL_HISTORY_URL = f"{KEPCO_BASE_URL}/MYM043D00"  # 건물별 월별 이력
BILL_DETAIL_URL = f"{KEPCO_BASE_URL}/MYM053D00"   # 요금상세


class SessionExpiredError(Exception):
    """세션이 만료되거나 로그인 화면으로 리다이렉트 되었을 때 발생하는 예외"""
    pass


class KepcoScraper:
    def __init__(self):
        self.driver = None
        self._last_error = ""

    # ─────────────────────────────────────────────
    # 1. 드라이버 초기화 (Chrome Remote Debug 연결)
    # ─────────────────────────────────────────────
    def init_driver(self):
        """
        Chrome Remote Debugging Port(9222)에 연결하여 드라이버 초기화.
        사전조건: 사용자가 Chrome을 디버그 모드로 실행 후 한전:ON 로그인 완료 상태.
        """
        options = Options()
        options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")

        try:
            self.driver = webdriver.Chrome(
                service=Service(ChromeDriverManager().install()),
                options=options
            )
            self.driver.implicitly_wait(10)
            print(f"[OK] Connected to existing Chrome. Current URL: {self.driver.current_url}")
            return True
        except Exception as e:
            err_str = str(e)
            print(f"[Chrome Remote Debug Error] {err_str}")
            if "connection refused" in err_str.lower() or "cannot connect" in err_str.lower() or "9222" in err_str:
                self._last_error = (
                    "Chrome 원격 디버깅 연결에 실패했습니다.\n\n"
                    "아래 순서를 따라 Chrome을 실행해 주세요:\n"
                    "1. 현재 열린 Chrome 창을 모두 닫습니다.\n"
                    "2. 앱의 [Chrome 실행] 버튼을 클릭하거나, 직접 터미널에서 다음 명령을 실행합니다:\n"
                    "   chrome.exe --remote-debugging-port=9222\n"
                    "3. 열린 Chrome에서 한전:ON 로그인을 완료합니다.\n"
                    "4. Chrome을 닫지 않고 앱에서 [수집 실행]을 클릭합니다."
                )
            else:
                self._last_error = f"Chrome 드라이버 오류: {err_str[:300]}"
            return False

    def close(self):
        """드라이버 연결 해제 (Chrome 자체는 닫지 않음)"""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None

    # ─────────────────────────────────────────────
    # 2. 세션 유효성 확인
    # ─────────────────────────────────────────────
    def check_session_active(self):
        """현재 한전:ON 로그인 세션이 유효한지 확인"""
        if not self.driver:
            raise SessionExpiredError("드라이버가 초기화되지 않았습니다.")

        try:
            current_url = self.driver.current_url.lower()
            if "login" in current_url:
                raise SessionExpiredError("로그인 세션이 만료되었습니다. 다시 로그인을 진행해주세요.")
            return True
        except SessionExpiredError:
            raise
        except Exception as e:
            print(f"세션 상태 확인 중 오류: {e}")
            return False

    # ─────────────────────────────────────────────
    # 3. 페이지 네비게이션 (URL 직접 이동 방식)
    # ─────────────────────────────────────────────
    def navigate_to_bill_list(self):
        """요금조회 건물 목록 페이지(MYM022D00)로 직접 이동."""
        self.driver.get(BILL_LIST_URL)
        time.sleep(4)
        self._check_session_on_timeout()

        # 건물 카드 로드 대기
        wait = WebDriverWait(self.driver, 15)
        wait.until(lambda d: d.execute_script(
            "return !!document.getElementById('mf_wfm_layout_ui_generator_0_txt_custNo')"
        ))
        time.sleep(1)
        print("[OK] 요금조회 건물 목록 페이지 로드 완료")
        return True

    def find_building_card_index(self, customer_number: str) -> int:
        """
        현재 페이지(MYM022D00)에서 고객번호에 해당하는 카드 인덱스를 찾는다.
        3페이지까지 순회하며 탐색.
        반환: 카드 인덱스 (0-based), 못 찾으면 -1
        """
        prev_first_cust = ""
        for page in range(1, 4):
            if page > 1:
                btn_exists = self.driver.execute_script(
                    f'return !!document.getElementById("mf_wfm_layout_pageList_page_{page}")'
                )
                if not btn_exists:
                    break

                # 현재 첫 번째 카드 고객번호 기억
                prev_first_cust = self.driver.execute_script(
                    'var el = document.getElementById("mf_wfm_layout_ui_generator_0_txt_custNo");'
                    'return el ? el.textContent.trim() : "";'
                )

                self.driver.execute_script(
                    f'document.getElementById("mf_wfm_layout_pageList_page_{page}").click()'
                )

                # 첫 번째 카드의 고객번호가 실제로 바뀔 때까지 대기
                old = prev_first_cust
                WebDriverWait(self.driver, 10).until(lambda d: d.execute_script(
                    'var el = document.getElementById("mf_wfm_layout_ui_generator_0_txt_custNo");'
                    'return el ? el.textContent.trim() : "";'
                ) != old)
                time.sleep(1)

            idx = self.driver.execute_script("""
                var target = arguments[0];
                var i = 0;
                while (true) {
                    var el = document.getElementById("mf_wfm_layout_ui_generator_" + i + "_txt_custNo");
                    if (!el) return -1;
                    if (el.textContent.trim() === target) return i;
                    i++;
                }
            """, customer_number)

            if idx >= 0:
                return idx

        return -1

    def select_building(self, customer_number: str):
        """
        요금조회 목록에서 해당 고객번호의 [청구요금 상세] 버튼(btn_moveDetail)을 클릭.
        MYM022D00 → MYM043D00 으로 이동.
        """
        idx = self.find_building_card_index(customer_number)
        if idx < 0:
            raise Exception(f"고객번호 {customer_number}를 건물 목록에서 찾을 수 없습니다.")

        btn_id = f"mf_wfm_layout_ui_generator_{idx}_btn_moveDetail"
        self.driver.execute_script(f'document.getElementById("{btn_id}").click()')
        time.sleep(4)
        self._check_session_on_timeout()
        print(f"[OK] 건물 ({customer_number}) 청구요금 상세(MYM043D00) 진입")
        return True

    def select_billing_month(self, target_month: str):
        """
        청구요금 상세(MYM043D00) 페이지에서 대상 청구년월의 [요금상세] 버튼을 클릭.
        target_month: "YYYY-MM" 형식 → 한전:ON 표시 형식 "YYYY.MM"
        MYM043D00 → MYM053D00 으로 이동.
        """
        kepco_month = target_month.replace("-", ".")

        # 대상 월 카드 인덱스 찾기
        card_idx = self.driver.execute_script("""
            var target = arguments[0];
            var i = 0;
            while (true) {
                var el = document.getElementById("mf_wfm_layout_ui_generator_" + i + "_txt_payYm");
                if (!el) return -1;
                if (el.textContent.trim() === target) return i;
                i++;
            }
        """, kepco_month)

        if card_idx < 0:
            raise Exception(f"청구년월 {target_month}을 이력 페이지에서 찾을 수 없습니다. (기본 3개월만 표시될 수 있음)")

        btn_id = f"mf_wfm_layout_ui_generator_{card_idx}_btn_goMapDetail"
        self.driver.execute_script(f'document.getElementById("{btn_id}").click()')
        time.sleep(5)
        self._check_session_on_timeout()
        print(f"[OK] {target_month} 요금상세(MYM053D00) 페이지 진입")
        return True

    def go_back_to_bill_list(self):
        """요금조회 건물 목록(MYM022D00)으로 직접 복귀."""
        return self.navigate_to_bill_list()

    # ─────────────────────────────────────────────
    # 4. 요금상세 페이지(MYM053D00) 데이터 추출
    #    — WebSquare DOM ID 기반 직접 추출
    # ─────────────────────────────────────────────
    def scrape_bill_data(self, building: dict, target_month: str) -> dict:
        """
        요금상세 페이지(MYM053D00)의 WebSquare DOM에서 데이터를 추출.
        JavaScript로 ID 기반 직접 접근하여 안정적으로 파싱.
        """
        time.sleep(2)

        data = self.driver.execute_script("""
            function getText(id) {
                var el = document.getElementById("mf_wfm_layout_" + id);
                return el ? el.textContent.trim() : "";
            }
            function getPayLabel(label) {
                // paylabel9~25 중 label과 일치하는 것의 pay 값 찾기
                for (var i = 9; i <= 25; i++) {
                    var lbl = getText("paylabel" + i);
                    if (lbl === label) return getText("pay" + i);
                }
                return "";
            }
            function getGenCharge(label) {
                // gen_charge_N_gen_title / gen_charge_N_gen_con
                for (var i = 0; i < 10; i++) {
                    var title = getText("gen_charge_" + i + "_gen_title");
                    if (title === label) return getText("gen_charge_" + i + "_gen_con");
                }
                // gen_charge_t_N 계열 (부가세, 전력기금 등)
                for (var i = 0; i < 10; i++) {
                    var title = getText("gen_charge_t_" + i + "_gen_title_t");
                    if (title === label) return getText("gen_charge_t_" + i + "_gen_con_t");
                }
                return "";
            }

            // 전기사용기간
            var gigan = getText("txb_gigan");

            // 당월 사용량 (wq_uuid는 동적이므로 innerText에서 추출)
            var totalUsage = getText("wq_uuid_2277") || "";

            // 부하별 사용량 — peak(kW) 행의 값들 (지침및사용량 테이블)
            // wq_uuid_2481="peak(kW)", 2483=경부하, 2485=중간부하, 2487=최대부하, 2489=심야경부하제외
            // 하지만 uuid가 동적일 수 있으므로 다른 방법 사용

            // 요금계산내역의 cal 필드에서 단가 추출
            var cal2 = getText("cal2"); // 심야(경부하) kW x 단가
            var cal4 = getText("cal4"); // 주간(중간부하)
            var cal6 = getText("cal6"); // 저녁(최대부하)

            // cal 필드에서 사용량과 단가 추출: "1574808 kW  x  93.7 원"
            function parseCal(calText) {
                var m = calText.replace(/,/g, "").match(/([\d.]+)\s*kW\s*x\s*([\d.]+)/);
                if (m) return {usage: parseFloat(m[1]), rate: parseFloat(m[2])};
                return {usage: 0, rate: 0};
            }

            var lightCal = parseCal(cal2);
            var midCal = parseCal(cal4);
            var maxCal = parseCal(cal6);

            // 최대수요전력 peak(kW) — 테이블에서 추출
            // "주간(중간부하)" peak, "저녁(최대부하)" peak
            var midPeak = 0, maxPeak = 0;
            var tables = document.querySelectorAll("table");
            for (var t = 0; t < tables.length; t++) {
                var text = tables[t].textContent;
                if (text.indexOf("최대수요전력") > -1 || (text.indexOf("peak") > -1 && text.indexOf("주간") > -1)) {
                    var rows = tables[t].querySelectorAll("tr");
                    for (var r = 0; r < rows.length; r++) {
                        var cells = rows[r].querySelectorAll("th, td");
                        var cellTexts = [];
                        for (var c = 0; c < cells.length; c++) cellTexts.push(cells[c].textContent.trim());
                        for (var c = 0; c < cellTexts.length; c++) {
                            if (cellTexts[c].indexOf("peak") > -1) {
                                if (c + 1 < cellTexts.length) midPeak = parseFloat(cellTexts[c+1].replace(/,/g, "")) || 0;
                                if (c + 2 < cellTexts.length) maxPeak = parseFloat(cellTexts[c+2].replace(/,/g, "")) || 0;
                            }
                        }
                    }
                    break;
                }
            }

            return {
                gigan: gigan,
                totalUsage: totalUsage,
                lightLoadUsage: lightCal.usage,
                midLoadUsage: midCal.usage,
                maxLoadUsage: maxCal.usage,
                lightLoadRate: lightCal.rate,
                midLoadRate: midCal.rate,
                maxLoadRate: maxCal.rate,
                midPeakKw: midPeak,
                maxPeakKw: maxPeak,
                baseFee: getPayLabel("기본요금") || getGenCharge("기본요금"),
                reserveBaseFee: getPayLabel("예비기본요금") || getGenCharge("예비기본요금"),
                usageFee: getPayLabel("전력량요금") || getGenCharge("전력량요금"),
                climateEnvFee: getPayLabel("기후환경요금") || getGenCharge("기후환경요금"),
                fuelAdjFee: getPayLabel("연료비조정액") || getGenCharge("연료비조정액"),
                powerFactorFee: getPayLabel("역률요금") || getGenCharge("역률요금")
                    || (function() {
                        var a = getPayLabel("지상역률료") || getGenCharge("지상역률료") || "0";
                        var b = getPayLabel("진상역률료") || getGenCharge("진상역률료") || "0";
                        var sum = parseInt(a.replace(/,/g,"")) + parseInt(b.replace(/,/g,""));
                        return sum !== 0 ? String(sum) : "";
                    })(),
                electricitySubtotal: getPayLabel("전기요금계"),
                vat: getPayLabel("부가가치세") || getGenCharge("부가가치세"),
                fund: getPayLabel("전력기금") || getGenCharge("전력기금"),
                roundingAdj: getPayLabel("원단위절사") || getGenCharge("원단위절사"),
                monthlyTotal: getPayLabel("당월요금계"),
                totalAmount: getPayLabel("청구금액"),
                contractType: getText("wq_uuid_2328"),
                lightLoadFee: getText("pay2"),
                midLoadFee: getText("pay4"),
                maxLoadFee: getText("pay6"),
            };
        """)

        # ── 숫자 변환 헬퍼 ──
        def to_int(val_str):
            if not val_str:
                return 0
            cleaned = re.sub(r'[^\d\-]', '', str(val_str))
            return int(cleaned) if cleaned and cleaned != '-' else 0

        def to_float(val_str):
            if not val_str:
                return 0.0
            cleaned = re.sub(r'[^\d.\-]', '', str(val_str))
            return float(cleaned) if cleaned and cleaned != '-' else 0.0

        # ── 전기사용기간 파싱 ──
        usage_start_date = None
        usage_end_date = None
        gigan = data.get('gigan', '')
        if gigan:
            # "01.01 ~ 01.31" 형식 → 청구년월에서 연도 추출
            year = target_month[:4]
            date_match = re.findall(r'(\d{2}\.\d{2})', gigan)
            if len(date_match) >= 2:
                try:
                    usage_start_date = datetime.strptime(f"{year}.{date_match[0]}", '%Y.%m.%d').date()
                    usage_end_date = datetime.strptime(f"{year}.{date_match[1]}", '%Y.%m.%d').date()
                except ValueError:
                    pass

        total_usage = to_float(data.get('totalUsage', ''))
        light_usage = data.get('lightLoadUsage', 0.0)
        mid_usage = data.get('midLoadUsage', 0.0)
        max_usage = data.get('maxLoadUsage', 0.0)

        if total_usage == 0.0 and (light_usage + mid_usage + max_usage) > 0:
            total_usage = light_usage + mid_usage + max_usage

        return {
            "building_id": building['building_id'],
            "building_name": building['name'],
            "customer_number": building['customer_number'],
            "billing_month": target_month,
            "usage_start_date": usage_start_date,
            "usage_end_date": usage_end_date,
            "total_usage": total_usage,
            "light_load_usage": light_usage,
            "mid_load_usage": mid_usage,
            "max_load_usage": max_usage,
            "light_load_peak_kw": 0.0,  # 경부하는 peak 데이터 없음
            "mid_load_peak_kw": float(data.get('midPeakKw', 0)),
            "max_load_peak_kw": float(data.get('maxPeakKw', 0)),
            "base_fee": to_int(data.get('baseFee')),
            "reserve_base_fee": to_int(data.get('reserveBaseFee')),
            "usage_fee": to_int(data.get('usageFee')),
            "light_load_fee": to_int(data.get('lightLoadFee')),
            "mid_load_fee": to_int(data.get('midLoadFee')),
            "max_load_fee": to_int(data.get('maxLoadFee')),
            "climate_env_fee": to_int(data.get('climateEnvFee')),
            "fuel_adj_fee": to_int(data.get('fuelAdjFee')),
            "power_factor_fee": to_int(data.get('powerFactorFee')),
            "electricity_subtotal": to_int(data.get('electricitySubtotal')),
            "vat": to_int(data.get('vat')),
            "fund": to_int(data.get('fund')),
            "rounding_adj": to_int(data.get('roundingAdj')),
            "monthly_total": to_int(data.get('monthlyTotal')),
            "total_amount": to_int(data.get('totalAmount')),
            "light_load_rate": data.get('lightLoadRate', 0.0),
            "mid_load_rate": data.get('midLoadRate', 0.0),
            "max_load_rate": data.get('maxLoadRate', 0.0),
            "contract_type": data.get('contractType') or building.get('contract_type', ''),
        }

    # ─────────────────────────────────────────────
    # 5. HTML 캡처 (디버깅용)
    # ─────────────────────────────────────────────
    def save_page_html(self, filename: str = "captured_page.html"):
        """현재 페이지의 HTML 소스를 파일로 저장 (디버깅용)"""
        if not self.driver:
            return None
        html = self.driver.page_source
        data_dir = os.path.join(parent_dir, "data")
        os.makedirs(data_dir, exist_ok=True)
        filepath = os.path.join(data_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[OK] HTML saved to: {filepath}")
        return filepath

    # ─────────────────────────────────────────────
    # 내부 헬퍼
    # ─────────────────────────────────────────────
    def _check_session_on_timeout(self):
        """타임아웃 시 세션 만료 여부 확인"""
        try:
            current_url = self.driver.current_url.lower()
            if "login" in current_url:
                raise SessionExpiredError("로그인 세션이 만료되었습니다. 다시 로그인을 진행해주세요.")
        except SessionExpiredError:
            raise
        except Exception:
            pass


if __name__ == "__main__":
    scraper = KepcoScraper()
    if scraper.init_driver():
        print("Driver Initialized successfully.")
        try:
            scraper.check_session_active()
            print("Session Active!")
            scraper.save_page_html("debug_current_page.html")
        except SessionExpiredError as e:
            print(f"Session Error: {e}")
        finally:
            scraper.close()
