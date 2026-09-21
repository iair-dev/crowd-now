/** 생성된 OpenAPI 스키마에서 화면이 쓰는 타입만 이름을 붙여 다시 내보낸다. */
import type { components } from './schema';

type Schemas = components['schemas'];

export type Freshness = Schemas['Freshness'];
export type CrowdState = Schemas['CrowdState'];
export type CardSummary = Schemas['CardSummary'];
export type PlaceSummary = Schemas['PlaceSummary'];
export type PlaceListResponse = Schemas['PlaceListResponse'];
export type RegionSummary = Schemas['RegionSummary'];
export type RegionListResponse = Schemas['RegionListResponse'];
export type PlaceDetail = Schemas['PlaceDetail'];
export type ForecastPoint = Schemas['ForecastPoint'];
export type HistoryResponse = Schemas['HistoryResponse'];
export type HistoryPoint = Schemas['HistoryPoint'];
export type RankingResponse = Schemas['RankingResponse'];
export type RankingItem = Schemas['RankingItem'];
export type ConfigResponse = Schemas['ConfigResponse'];
export type HealthResponse = Schemas['HealthResponse'];
export type EventItem = Schemas['EventItem'];
export type ParkingBlock = Schemas['ParkingBlock'];
export type TransitBlock = Schemas['TransitBlock'];
export type LiveTransit = Schemas['LiveTransit'];
export type SubwayStation = Schemas['SubwayStation'];
export type ParkingLot = Schemas['ParkingLot'];
export type BikeStation = Schemas['BikeStation'];
export type WeatherBlock = Schemas['WeatherBlock'];
export type AirBlock = Schemas['AirBlock'];
export type TrafficBlock = Schemas['TrafficBlock'];
export type BikeBlock = Schemas['BikeBlock'];
export type Demographics = Schemas['Demographics'];

export type FreshnessStatus = Freshness['status'];
export type SortOption = 'least_crowded' | 'most_crowded' | 'name';
export type RankingKind = 'least_crowded' | 'most_crowded' | 'with_events';
