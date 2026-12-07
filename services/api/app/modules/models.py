"""Import every module's models so they register on ``Base.metadata`` (used by Alembic)."""

from app.modules.address_warnings.models import Ack as AddressWarningAck
from app.modules.address_warnings.models import Category as AddressWarningCategory
from app.modules.address_warnings.models import Marker as AddressWarningMarker
from app.modules.address_warnings.models import Reveal as AddressWarningReveal
from app.modules.ai.models import AiSettingsRow, Analysis, Anomaly, ModelDecision
from app.modules.analytics.models import Notification, Scenario, Schedule
from app.modules.analytics.models import Report as AnalyticsReport
from app.modules.appinfo.models import AppRating
from app.modules.audit.models import AuditLog, Change
from app.modules.auditor.models import AuditorNote, AuditorNoteRecipient
from app.modules.availability.models import AvailabilitySlot
from app.modules.basemap.models import Basemap
from app.modules.capacity.models import (
    AccountRequest,
    Activation,
    BedType,
    Choice,
    Hospital,
    KindMenu,
    KindSetting,
    NominalList,
    Proposal,
    Specialty,
    Transport,
)
from app.modules.capacity.models import Status as CapacityStatus
from app.modules.checklist.models import Checklist, ChecklistTask
from app.modules.coastal.models import Beach, BeachDay, CoastalAlert, CoastalSettings, MarineHour, Presence, RiskModel
from app.modules.contact.models import ContactEvent, ContactRequest
from app.modules.content.models import GuideItem, GuideTopic, Revision, SafetyTip
from app.modules.crisis.models import (
    Axis,
    AxisEvent,
    AxisIncident,
    AxisLesson,
    Counter,
    DeclarationRequest,
    DirectiveEvent,
    DirectiveTarget,
    Dismissal,
    Evacuation,
    Need,
    Seat,
    SeatRouting,
    SeatUpdate,
    Shelter,
    Sitrep,
)
from app.modules.crisis.models import (
    Directive as CrisisDirective,
)
from app.modules.crisis_command.models import Activation as CrisisCommandActivation
from app.modules.crisis_command.models import IncomingInstruction
from app.modules.decision.models import CommandDecision, CommandVoice, ProcedureChunk
from app.modules.doctors.models import Doctor, DoctorReview
from app.modules.drill.models import Booking as DrillBooking
from app.modules.drill.models import Evaluation as DrillEvaluation
from app.modules.drill.models import Exercise as DrillExercise
from app.modules.drill.models import Inject as DrillInject
from app.modules.drill.models import Participant as DrillParticipant
from app.modules.drill.models import Response as DrillResponse
from app.modules.drill.models import StressRun as DrillStressRun
from app.modules.drones.models import DroneAlert, DroneTelemetry, DroneZone
from app.modules.evidence.models import Anchor, Leaf
from app.modules.features.models import FeatureRule
from app.modules.field_drawing.models import Drawing as FieldDrawing
from app.modules.field_drawing.models import Event as FieldDrawingEvent
from app.modules.field_drawing.models import Symbol as FieldSymbol
from app.modules.forecast.models import ForecastRun
from app.modules.geo.models import Delegation, Gouvernorat, Layer, LayerFeature, LayerImport, LayerRevision
from app.modules.identity.models import Account, Consent, EmailCode, ErasureRequest, Profile
from app.modules.inspections.models import (
    Inspection,
    Inspector,
    MissionSite,
    OrderNote,
    Recommendation,
)
from app.modules.inspections.models import Mission as InspectionMission
from app.modules.inspections.models import Policy as InspectionPolicy
from app.modules.inspections.models import Profile as InspectionProfile
from app.modules.inventory.models import Agent, AgentSkill, Category, InventoryRevision, Stock, UnitCheck
from app.modules.knowledge.models import IndexState, MemoryEntry, MemoryEntryVersion, SearchDoc
from app.modules.learning.models import LearnedModel, TrainingJob
from app.modules.learning.models import Sample as LearningSample
from app.modules.liaison.models import Body as LiaisonBody
from app.modules.liaison.models import BodyAccount as LiaisonBodyAccount
from app.modules.liaison.models import Call as LiaisonCall
from app.modules.liaison.models import IncidentLevel as LiaisonIncidentLevel
from app.modules.liaison.models import Official as LiaisonOfficial
from app.modules.liaison.models import Party as LiaisonParty
from app.modules.medical.models import FileKey, FileOpening, LockedFile
from app.modules.monitoring.models import GrafanaViewer
from app.modules.notify.models import Device, Dispatch, Message, OrgDigest, Outbox
from app.modules.ops.models import (
    Assignment,
    Callout,
    CalloutTarget,
    CasualtyCount,
    CasualtyTransport,
    CrewAlert,
    CrewEvent,
    CrewPosition,
    Directive,
    DirectiveAck,
    FieldAttachment,
    FieldReport,
    Incident,
    IncidentSite,
    LevelState,
    ReportTemplate,
    Resource,
    Shift,
    StaffDevice,
    TimelineEvent,
    Unit,
)
from app.modules.orgs.models import (
    Certificate,
    Document,
    DocumentVersion,
    Equipment,
    Hazmat,
    Invitation,
    MapFeature,
    Member,
    Organization,
    TeamMember,
)
from app.modules.par.models import Closure as ParClosure
from app.modules.par.models import Event as ParEvent
from app.modules.par.models import Missing as ParMissing
from app.modules.par.models import Setting as ParSetting
from app.modules.par.models import Sitrep as ParSitrep
from app.modules.par.models import Team as ParTeam
from app.modules.personnel.models import Absence as PersonnelAbsence
from app.modules.personnel.models import Event as PersonnelEvent
from app.modules.places.models import SavedPlace
from app.modules.programmes.models import Programme, ProgrammePoint, ProgrammeRevision
from app.modules.programmes.securing_models import (
    Securing,
    SecuringCase,
    SecuringDisclosure,
    SecuringDocument,
    SecuringLesson,
    SecuringLog,
    SecuringReport,
    SecuringResource,
    SecuringType,
)
from app.modules.references.models import RefItem, RefList
from app.modules.register.models import Attachment as RegisterAttachment
from app.modules.register.models import Counter as RegisterCounter
from app.modules.register.models import Dispatch as RegisterDispatch
from app.modules.register.models import DispatchTarget as RegisterDispatchTarget
from app.modules.register.models import Document as RegisterDocument
from app.modules.register.models import Hazard as RegisterHazard
from app.modules.register.models import Link as RegisterLink
from app.modules.register.models import Recommendation as RegisterRecommendation
from app.modules.register.models import Reply as RegisterReply
from app.modules.register.models import Revision as RegisterRevision
from app.modules.reports.models import Media, Report, StatusHistory
from app.modules.rewards.models import (
    BadgeAward,
    ConsumerCursor,
    LedgerEntry,
    Nomination,
    PendingAward,
    RewardCertificate,
    RewardRule,
)
from app.modules.safety.models import Alert as SafetyAlert
from app.modules.safety.models import AlertRecipient as SafetyAlertRecipient
from app.modules.safety.models import Invitation as SafetyInvitation
from app.modules.safety.models import Link as SafetyLink
from app.modules.safety.models import LiveShare, LocationHistory, LocationPoint, SafetyCheck
from app.modules.schedule.models import Item as ScheduleItem
from app.modules.schedule.models import Period as SchedulePeriod
from app.modules.schedule.models import Setting as ScheduleSetting
from app.modules.schedule.models import SuggestionDismissal
from app.modules.schedule.models import Template as ScheduleTemplate
from app.modules.screens.models import DisplayItem, DisplayItemKind, DisplayPairing, DisplayScreen
from app.modules.sensors.models import SensorDevice, SensorReading
from app.modules.snacr.models import Alias as SnacrAlias
from app.modules.snacr.models import Damage as SnacrDamage
from app.modules.snacr.models import Dataset as SnacrDataset
from app.modules.snacr.models import Intervention as SnacrIntervention
from app.modules.snacr.models import Plan as SnacrPlan
from app.modules.snacr.models import SpecialRisk
from app.modules.strategies.models import StrategyItem
from app.modules.streams.models import LiveStream, StreamDetection, StreamLocation, StreamSegment
from app.modules.survey.models import Assignee as SurveyAssignee
from app.modules.survey.models import Capture as SurveyCapture
from app.modules.survey.models import Conflict as SurveyConflict
from app.modules.survey.models import Point as SurveyPoint
from app.modules.survey.models import Preset as SurveyPreset
from app.modules.survey.models import SurveyLayer
from app.modules.survey.models import TeamGroup as SurveyTeamGroup
from app.modules.survey.models import TeamMember as SurveyTeamMember
from app.modules.sync.models import Client as SyncClient
from app.modules.telephony.models import Call, Conference, OperatorEndpoint, SmsInbound
from app.modules.towers.models import CameraTower, TowerEvent
from app.modules.tracking.models import CardLoad as TrackingCardLoad
from app.modules.tracking.models import CardNumber as TrackingCardNumber
from app.modules.tracking.models import CardTopup as TrackingCardTopup
from app.modules.tracking.models import Device as TrackingDevice
from app.modules.tracking.models import Fix as TrackingFix
from app.modules.tracking.models import Group as TrackingGroup
from app.modules.tracking.models import KindRule as TrackingKindRule
from app.modules.tracking.models import Link as TrackingLink
from app.modules.tracking.models import OdoDay as TrackingOdoDay
from app.modules.tracking.models import OdoFix as TrackingOdoFix
from app.modules.tracking.models import OilChange as TrackingOilChange
from app.modules.tracking.models import Settings as TrackingSettings
from app.modules.tracking.models import Stop as TrackingStop
from app.modules.tracking.models import StopSite as TrackingStopSite
from app.modules.tracking.models import Voucher as TrackingVoucher
from app.modules.training.models import Assignment as TrainingAssignment
from app.modules.training.models import Attempt as TrainingAttempt
from app.modules.training.models import Campaign as TrainingCampaign
from app.modules.training.models import DeviceSync as TrainingDeviceSync
from app.modules.training.models import Kind as TrainingKind
from app.modules.training.models import Lesson as TrainingLesson
from app.modules.training.models import LessonQuestion as TrainingLessonQuestion
from app.modules.training.models import Media as TrainingMedia
from app.modules.training.models import Question as TrainingQuestion
from app.modules.training.models import Setting as TrainingSetting
from app.modules.training.models import Slot as TrainingSlot
from app.modules.training.models import Suggestion as TrainingSuggestion
from app.modules.training.models import Topic as TrainingTopic
from app.modules.training.models import UnitHead as TrainingUnitHead
from app.modules.volunteers.models import Volunteer, VolunteerReview
from app.modules.weather.models import AlertSuggestion, GridPoint, Observation, Rule
from app.modules.window.models import SavedSearch as WindowSavedSearch
from app.modules.window.models import Synonym as WindowSynonym
from app.modules.window.models import WindowDelegation, WindowEvent

__all__ = [
    "Account",
    "AccountRequest",
    "Activation",
    "AddressWarningAck",
    "AddressWarningCategory",
    "AddressWarningMarker",
    "AddressWarningReveal",
    "Agent",
    "AgentSkill",
    "AiSettingsRow",
    "AlertSuggestion",
    "Analysis",
    "AnalyticsReport",
    "Anchor",
    "Anomaly",
    "AppRating",
    "Assignment",
    "AuditLog",
    "AuditorNote",
    "AuditorNoteRecipient",
    "AvailabilitySlot",
    "Axis",
    "AxisEvent",
    "AxisIncident",
    "AxisLesson",
    "BadgeAward",
    "Basemap",
    "Beach",
    "BeachDay",
    "BedType",
    "Call",
    "Callout",
    "CalloutTarget",
    "CameraTower",
    "CapacityStatus",
    "CasualtyCount",
    "CasualtyTransport",
    "Category",
    "Certificate",
    "Change",
    "Checklist",
    "ChecklistTask",
    "Choice",
    "CoastalAlert",
    "CoastalSettings",
    "CommandDecision",
    "CommandVoice",
    "Conference",
    "Consent",
    "ConsumerCursor",
    "ContactEvent",
    "ContactRequest",
    "Counter",
    "CrewAlert",
    "CrewEvent",
    "CrewPosition",
    "CrisisCommandActivation",
    "CrisisDirective",
    "DeclarationRequest",
    "Delegation",
    "Device",
    "Directive",
    "DirectiveAck",
    "DirectiveEvent",
    "DirectiveTarget",
    "Dismissal",
    "Dispatch",
    "DisplayItem",
    "DisplayItemKind",
    "DisplayPairing",
    "DisplayScreen",
    "Doctor",
    "DoctorReview",
    "Document",
    "DocumentVersion",
    "DrillBooking",
    "DrillEvaluation",
    "DrillExercise",
    "DrillInject",
    "DrillParticipant",
    "DrillResponse",
    "DrillStressRun",
    "DroneAlert",
    "DroneTelemetry",
    "DroneZone",
    "EmailCode",
    "Equipment",
    "ErasureRequest",
    "Evacuation",
    "FeatureRule",
    "FieldAttachment",
    "FieldDrawing",
    "FieldDrawingEvent",
    "FieldReport",
    "FieldSymbol",
    "FileKey",
    "FileOpening",
    "ForecastRun",
    "Gouvernorat",
    "GrafanaViewer",
    "GridPoint",
    "GuideItem",
    "GuideTopic",
    "Hazmat",
    "Hospital",
    "Incident",
    "IncidentSite",
    "IncomingInstruction",
    "IndexState",
    "Inspection",
    "InspectionMission",
    "InspectionPolicy",
    "InspectionProfile",
    "Inspector",
    "InventoryRevision",
    "Invitation",
    "KindMenu",
    "KindSetting",
    "Layer",
    "LayerFeature",
    "LayerImport",
    "LayerRevision",
    "Leaf",
    "LearnedModel",
    "LearningSample",
    "LedgerEntry",
    "LevelState",
    "LiaisonBody",
    "LiaisonBodyAccount",
    "LiaisonCall",
    "LiaisonIncidentLevel",
    "LiaisonOfficial",
    "LiaisonParty",
    "LiveShare",
    "LiveStream",
    "LocationHistory",
    "LocationPoint",
    "LockedFile",
    "MapFeature",
    "MarineHour",
    "Media",
    "Member",
    "MemoryEntry",
    "MemoryEntryVersion",
    "Message",
    "MissionSite",
    "ModelDecision",
    "Need",
    "NominalList",
    "Nomination",
    "Notification",
    "Observation",
    "OperatorEndpoint",
    "OrderNote",
    "OrgDigest",
    "Organization",
    "Outbox",
    "ParClosure",
    "ParEvent",
    "ParMissing",
    "ParSetting",
    "ParSitrep",
    "ParTeam",
    "PendingAward",
    "PersonnelAbsence",
    "PersonnelEvent",
    "Presence",
    "ProcedureChunk",
    "Profile",
    "Programme",
    "ProgrammePoint",
    "ProgrammeRevision",
    "Proposal",
    "Recommendation",
    "RefItem",
    "RefList",
    "RegisterAttachment",
    "RegisterCounter",
    "RegisterDispatch",
    "RegisterDispatchTarget",
    "RegisterDocument",
    "RegisterHazard",
    "RegisterLink",
    "RegisterRecommendation",
    "RegisterReply",
    "RegisterRevision",
    "Report",
    "ReportTemplate",
    "Resource",
    "Revision",
    "RewardCertificate",
    "RewardRule",
    "RiskModel",
    "Rule",
    "SafetyAlert",
    "SafetyAlertRecipient",
    "SafetyCheck",
    "SafetyInvitation",
    "SafetyLink",
    "SafetyTip",
    "SavedPlace",
    "Scenario",
    "Schedule",
    "ScheduleItem",
    "SchedulePeriod",
    "ScheduleSetting",
    "ScheduleTemplate",
    "SearchDoc",
    "Seat",
    "SeatRouting",
    "SeatUpdate",
    "Securing",
    "SecuringCase",
    "SecuringDisclosure",
    "SecuringDocument",
    "SecuringLesson",
    "SecuringLog",
    "SecuringReport",
    "SecuringResource",
    "SecuringType",
    "SensorDevice",
    "SensorReading",
    "Shelter",
    "Shift",
    "Sitrep",
    "SmsInbound",
    "SnacrAlias",
    "SnacrDamage",
    "SnacrDataset",
    "SnacrIntervention",
    "SnacrPlan",
    "SpecialRisk",
    "Specialty",
    "StaffDevice",
    "StatusHistory",
    "Stock",
    "StrategyItem",
    "StreamDetection",
    "StreamLocation",
    "StreamSegment",
    "SuggestionDismissal",
    "SurveyAssignee",
    "SurveyCapture",
    "SurveyConflict",
    "SurveyLayer",
    "SurveyPoint",
    "SurveyPreset",
    "SurveyTeamGroup",
    "SurveyTeamMember",
    "SyncClient",
    "TeamMember",
    "TimelineEvent",
    "TowerEvent",
    "TrackingCardLoad",
    "TrackingCardNumber",
    "TrackingCardTopup",
    "TrackingDevice",
    "TrackingFix",
    "TrackingGroup",
    "TrackingKindRule",
    "TrackingLink",
    "TrackingOdoDay",
    "TrackingOdoFix",
    "TrackingOilChange",
    "TrackingSettings",
    "TrackingStop",
    "TrackingStopSite",
    "TrackingVoucher",
    "TrainingAssignment",
    "TrainingAttempt",
    "TrainingCampaign",
    "TrainingDeviceSync",
    "TrainingJob",
    "TrainingKind",
    "TrainingLesson",
    "TrainingLessonQuestion",
    "TrainingMedia",
    "TrainingQuestion",
    "TrainingSetting",
    "TrainingSlot",
    "TrainingSuggestion",
    "TrainingTopic",
    "TrainingUnitHead",
    "Transport",
    "Unit",
    "UnitCheck",
    "Volunteer",
    "VolunteerReview",
    "WindowDelegation",
    "WindowEvent",
    "WindowSavedSearch",
    "WindowSynonym",
]
