import type { components } from './schema';

type Schemas = components['schemas'];

export type MatchingProfile = Schemas['MatchingProfile'];
export type Run = Schemas['RunOut'];
export type ResultItem = Schemas['ItemOut'];
export type PlaceToCall = Schemas['PlaceToCall'];
export type Reason = Schemas['ReasonOut'];
export type ServiceDetail = Schemas['ServiceDetail'];
export type ServicePhoto = Schemas['ServicePhoto'];
export type Assessment = Schemas['AssessmentOut'];
export type Concern = Schemas['ConcernOut'];
export type Interpretation = Schemas['InterpretOut'];
export type FieldError = Schemas['FieldError'];
