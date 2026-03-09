"""
한전:ON 각 단계별 HTML 캡처 스크립트.

사용법:
1. Chrome을 디버그 모드로 실행 후 한전:ON 로그인
2. 이 스크립트 실행: python scraper/capture_html.py
3. 안내에 따라 각 페이지에서 HTML 캡처
4. data/ 폴더에 저장된 HTML 파일로 파싱 로직 개발
"""
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from scraper.kepco_scraper import KepcoScraper, SessionExpiredError


def main():
    scraper = KepcoScraper()

    print("=" * 60)
    print("한전:ON HTML 캡처 도구")
    print("=" * 60)
    print()
    print("사전 조건:")
    print("  - Chrome이 --remote-debugging-port=9222로 실행 중")
    print("  - 한전:ON 로그인 완료 상태")
    print()

    if not scraper.init_driver():
        print(f"[FAIL] {scraper._last_error}")
        return

    try:
        scraper.check_session_active()
        print("[OK] 세션 유효")
    except SessionExpiredError as e:
        print(f"[FAIL] {e}")
        scraper.close()
        return

    print()
    print("-" * 60)

    while True:
        print()
        print("캡처 옵션:")
        print("  1. 현재 페이지 HTML 캡처")
        print("  2. 요금조회 목록으로 이동 후 캡처")
        print("  3. 특정 건물의 청구요금 상세 페이지 캡처")
        print("  4. 종료")
        print()
        choice = input("선택 (1-4): ").strip()

        if choice == "1":
            print(f"  현재 URL: {scraper.driver.current_url}")
            path = scraper.save_page_html("capture_current.html")
            print(f"  저장 완료: {path}")

        elif choice == "2":
            print("  마이 > 요금조회로 이동 중...")
            try:
                scraper.navigate_to_bill_list()
                path = scraper.save_page_html("capture_bill_list.html")
                print(f"  저장 완료: {path}")
            except Exception as e:
                print(f"  이동 실패: {e}")
                print("  현재 페이지를 대신 캡처합니다.")
                scraper.save_page_html("capture_bill_list_fallback.html")

        elif choice == "3":
            from config import TARGET_BUILDINGS
            print("  등록된 건물:")
            for i, b in enumerate(TARGET_BUILDINGS):
                print(f"    {i+1}. {b['name']} ({b['customer_number']})")
            idx = input("  건물 번호 선택: ").strip()
            try:
                b = TARGET_BUILDINGS[int(idx) - 1]
                print(f"  {b['name']} 선택 → 청구요금 상세 진입 중...")
                scraper.select_building(b['customer_number'])
                path = scraper.save_page_html(f"capture_detail_{b['name']}.html")
                print(f"  저장 완료: {path}")

                more = input("  이 건물의 요금상세도 캡처? (y/n): ").strip()
                if more.lower() == 'y':
                    month = input("  청구년월 입력 (YYYY-MM): ").strip()
                    scraper.select_billing_month(month)
                    path = scraper.save_page_html(f"capture_fee_detail_{b['name']}_{month}.html")
                    print(f"  저장 완료: {path}")

            except (IndexError, ValueError):
                print("  잘못된 입력입니다.")
            except Exception as e:
                print(f"  오류: {e}")
                scraper.save_page_html("capture_error.html")

        elif choice == "4":
            break
        else:
            print("  잘못된 입력입니다.")

    scraper.close()
    print("종료.")


if __name__ == "__main__":
    main()
