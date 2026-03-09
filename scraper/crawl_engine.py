import os
import sys
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from database.db_manager import Session
from database.models import ElectricityBill, CrawlLog
from scraper.kepco_scraper import KepcoScraper, SessionExpiredError
from config import TARGET_BUILDINGS


class CrawlEngine:
    def __init__(self):
        self.scraper = KepcoScraper()

    def start_crawling(self, target_month: str, overwrite: bool = False):
        """
        실제 업무 흐름 기반 크롤링 메인 엔트리포인트.

        흐름:
        1. Chrome Remote Debug 연결
        2. 세션 유효성 확인
        3. 마이 > 요금조회 건물 목록으로 이동
        4. 건물별 루프:
           a. 건물 카드에서 [청구요금 상세] 클릭
           b. 대상 월의 [요금상세] 클릭
           c. HTML 파싱 → 22개 항목 추출
           d. DB 저장
           e. 마이 > 요금조회로 복귀
        5. 완료 처리
        """
        session = Session()
        buildings = TARGET_BUILDINGS
        completed_buildings = []
        failed_buildings = []

        # 수집 이력 생성
        crawl_log = CrawlLog(
            target_month=target_month,
            status="RUNNING",
            total_buildings=len(buildings),
            success_count=0,
            fail_count=0
        )
        session.add(crawl_log)
        session.commit()

        yield {"type": "status", "message": "Chrome WebDriver 연결 중..."}

        try:
            # 1. 드라이버 연결
            success = self.scraper.init_driver()
            if not success:
                error_msg = self.scraper._last_error or "Chrome Driver 초기화 실패"
                raise Exception(error_msg)

            # 2. 세션 확인
            yield {"type": "status", "message": "로그인 세션 상태 확인 중..."}
            self.scraper.check_session_active()

            # 3. 요금조회 건물 목록으로 이동
            yield {"type": "status", "message": "마이 > 요금조회 페이지로 이동 중..."}
            self.scraper.navigate_to_bill_list()

            yield {"type": "status", "message": f"{target_month} 데이터 수집을 시작합니다. (총 {len(buildings)}개 건물)"}

            # 4. 건물별 순차 크롤링
            for idx, building in enumerate(buildings):
                bld_name = building['name']
                cust_num = building['customer_number']

                # 중복 확인
                existing = session.query(ElectricityBill).filter_by(
                    building_id=building['building_id'],
                    billing_month=target_month
                ).first()

                if existing and not overwrite:
                    yield {
                        "type": "progress",
                        "building": bld_name,
                        "status": "SKIPPED (이미 존재)",
                        "current": idx + 1,
                        "total": len(buildings)
                    }
                    completed_buildings.append(bld_name)
                    crawl_log.success_count += 1
                    continue

                yield {
                    "type": "progress",
                    "building": bld_name,
                    "status": "수집 중...",
                    "current": idx + 1,
                    "total": len(buildings)
                }

                try:
                    # 4a. 건물 선택 → 청구요금 상세
                    self.scraper.select_building(cust_num)

                    # 4b. 대상 월 선택 → 요금상세
                    self.scraper.select_billing_month(target_month)

                    # 4c. HTML 파싱
                    data = self.scraper.scrape_bill_data(building, target_month)

                    # 4d. DB 저장
                    if existing and overwrite:
                        for key, value in data.items():
                            setattr(existing, key, value)
                    else:
                        new_bill = ElectricityBill(**data)
                        session.add(new_bill)

                    session.commit()
                    crawl_log.success_count += 1
                    completed_buildings.append(bld_name)

                    yield {
                        "type": "progress",
                        "building": bld_name,
                        "status": "SUCCESS",
                        "current": idx + 1,
                        "total": len(buildings)
                    }

                except SessionExpiredError:
                    failed_buildings.append(bld_name)
                    # 이후 건물들도 미완료 목록에 추가
                    for remaining in buildings[idx + 1:]:
                        failed_buildings.append(remaining['name'])
                    raise

                except Exception as e:
                    session.rollback()
                    crawl_log.fail_count += 1
                    failed_buildings.append(bld_name)
                    yield {
                        "type": "progress",
                        "building": bld_name,
                        "status": f"FAILED: {str(e)[:100]}",
                        "current": idx + 1,
                        "total": len(buildings)
                    }

                # 4e. 요금조회 건물 목록으로 복귀
                try:
                    self.scraper.go_back_to_bill_list()
                except Exception as e:
                    print(f"[WARN] 목록 복귀 실패, 재시도: {e}")
                    try:
                        self.scraper.go_back_to_bill_list()
                    except Exception:
                        raise Exception("요금조회 목록으로 복귀할 수 없습니다. 수집을 중단합니다.")

            # 5. 완료 처리
            crawl_log.status = "SUCCESS" if crawl_log.fail_count == 0 else "PARTIAL"
            session.commit()

            summary = f"수집 완료! 성공: {crawl_log.success_count}건, 실패: {crawl_log.fail_count}건"
            if failed_buildings:
                summary += f"\n실패 건물: {', '.join(failed_buildings)}"

            yield {"type": "done", "message": summary}

        except SessionExpiredError as e:
            crawl_log.status = "FAILED"
            crawl_log.error_message = "세션 만료로 수집 중단"
            session.commit()

            detail = (
                f"세션 만료로 수집이 중단되었습니다.\n\n"
                f"완료된 건물 ({len(completed_buildings)}건): {', '.join(completed_buildings) if completed_buildings else '없음'}\n"
                f"미완료 건물 ({len(failed_buildings)}건): {', '.join(failed_buildings) if failed_buildings else '없음'}\n\n"
                f"Chrome에서 한전:ON 재로그인 후 미완료 건물을 다시 수집해주세요."
            )
            yield {"type": "error", "message": detail}

        except Exception as e:
            crawl_log.status = "FAILED"
            crawl_log.error_message = str(e)[:500]
            session.commit()
            yield {"type": "error", "message": str(e)}

        finally:
            self.scraper.close()
            session.close()


if __name__ == "__main__":
    engine = CrawlEngine()
    for update in engine.start_crawling("2026-01", overwrite=True):
        print(update)
