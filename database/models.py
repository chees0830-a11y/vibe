from sqlalchemy import Column, Integer, BigInteger, String, Float, Date, DateTime, UniqueConstraint, func
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class ElectricityBill(Base):
    """
    전력비 청구 내역 메인 테이블
    Unique Constraint: (building_id, billing_month) 단일 건물에 대해 해당 연월의 데이터는 1건만 존재해야 함.
    """
    __tablename__ = 'electricity_bill'

    id = Column(Integer, primary_key=True, autoincrement=True)
    building_id = Column(String(50), nullable=False)        # ex: B001
    building_name = Column(String(100), nullable=False)      # ex: 본사 사옥
    customer_number = Column(String(50), nullable=False)     # ex: 1234567890
    billing_month = Column(String(7), nullable=False)        # ex: 2024-01 (YYYY-MM 형식)

    # 전기사용기간
    usage_start_date = Column(Date, nullable=True)                     # 전기사용기간 시작일
    usage_end_date = Column(Date, nullable=True)                       # 전기사용기간 종료일

    # 사용량 항목 (kWh)
    total_usage = Column(Float, nullable=False, default=0.0)           # 당월 총 사용량 (kWh)
    light_load_usage = Column(Float, nullable=False, default=0.0)      # 경부하 사용량
    mid_load_usage = Column(Float, nullable=False, default=0.0)        # 중간부하 사용량
    max_load_usage = Column(Float, nullable=False, default=0.0)        # 최대부하 사용량

    # 최대수요전력 peak (kW)
    light_load_peak_kw = Column(Float, nullable=True)                  # 심야(경부하) peak(kW)
    mid_load_peak_kw = Column(Float, nullable=True)                    # 주간(중간부하) peak(kW)
    max_load_peak_kw = Column(Float, nullable=True)                    # 저녁(최대부하) peak(kW)

    # 세부 요금 항목
    base_fee = Column(BigInteger, nullable=False, default=0)              # 기본요금
    reserve_base_fee = Column(BigInteger, nullable=False, default=0)      # 예비기본요금
    usage_fee = Column(BigInteger, nullable=False, default=0)             # 전력량요금
    light_load_fee = Column(BigInteger, nullable=False, default=0)        # 심야(경부하) 요금
    mid_load_fee = Column(BigInteger, nullable=False, default=0)          # 주간(중간부하) 요금
    max_load_fee = Column(BigInteger, nullable=False, default=0)          # 저녁(최대부하) 요금
    climate_env_fee = Column(BigInteger, nullable=False, default=0)       # 기후환경요금
    fuel_adj_fee = Column(BigInteger, nullable=False, default=0)          # 연료비조정액
    power_factor_fee = Column(BigInteger, nullable=False, default=0)      # 역률요금(할인/할증)
    electricity_subtotal = Column(BigInteger, nullable=False, default=0)  # 전기요금계
    vat = Column(BigInteger, nullable=False, default=0)                   # 부가가치세
    fund = Column(BigInteger, nullable=False, default=0)                  # 전력산업기반기금
    rounding_adj = Column(BigInteger, nullable=False, default=0)          # 원단위절사
    monthly_total = Column(BigInteger, nullable=False, default=0)         # 당월요금계
    total_amount = Column(BigInteger, nullable=False, default=0)          # 청구금액

    # 단가 항목 (원/kWh) - 실제 청구서 기반 계산된 실효 단가
    light_load_rate = Column(Float, nullable=True)
    mid_load_rate = Column(Float, nullable=True)
    max_load_rate = Column(Float, nullable=True)

    # 기타 정보
    contract_type = Column(String(50), nullable=True)                  # 계약종별 (ex: 일반용(갑) 저압)
    billing_date = Column(Date, nullable=True)                         # 청구일자
    due_date = Column(Date, nullable=True)                             # 납기일

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('building_id', 'billing_month', name='uq_building_month'),
    )


class CrawlLog(Base):
    """
    수집 실행 이력 테이블
    언제, 누구에 의해, 어떤 연월 데이터를 수집했는지, 결과는 어떠한지 기록
    """
    __tablename__ = 'crawl_log'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    target_month = Column(String(7), nullable=False)          # 수집 대상 청구년월 (YYYY-MM)
    status = Column(String(20), nullable=False)               # SUCCESS, PARTIAL, FAILED
    total_buildings = Column(Integer, nullable=False, default=0)
    success_count = Column(Integer, nullable=False, default=0)
    fail_count = Column(Integer, nullable=False, default=0)
    error_message = Column(String(500), nullable=True)
    
    created_at = Column(DateTime, server_default=func.now())
