/*
***************************************************************************  
**  Program  : Header file: OTGW-Core.h
**  Version  : v2.0.5-beta.11
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  Borrowed from OpenTherm library from: 
**      https://github.com/jpraus/arduino-opentherm
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************       
*/  

#ifndef OTGWCore_h
#define OTGWCore_h

#include <type_traits>   // std::is_trivially_copyable for OTFrameMsg static_assert (TASK-865.5)
#include <platform.h>    // PlatformQueue/PlatformMutex + platformQueue*/platformMutex* shims (TASK-865.5)

// OTGW Serial 2 network port
// AsyncSimpleTelnet<1> in streaming mode — AsyncTCP transport (non-blocking writes).
// ONE client. This port is a bidirectional serial bridge and the library has no
// per-client stream identity: read() returns a bare int, and available()/read()
// serve whichever slot has data. Two clients writing at once therefore splice into
// one PIC command stream (TASK-1116). The slot was <2> for "HA + one debug
// consumer"; a passive second consumer is now refused too, because the library
// cannot tell a reader from a writer. A reconnect from the same address still
// takes over the session, so a client that crashed can reclaim the port.
// Negotiation is forced to NEG_OFF at begin() (startPICStream): port 25238 is a RAW
// serial bridge for OTmonitor, so binary 0xFF bytes must pass through untouched —
// the library default NEG_REFUSE would parse/strip them as telnet IAC (TASK-866/879).
#define OTGW_SERIAL_PORT 25238     // changed the port to original default of OTmonitor
AsyncSimpleTelnet<1> OTGWstream(OTGW_SERIAL_PORT);

//Depends on the library
#define OTGW_COMMAND_TOPIC "command"

// PIC serial line buffer sizes. Hoisted here (TASK-865.5) from inside
// handlePICSerial() so the OT-frame producer/consumer queue (OTFrameMsg.line)
// and the serial read loop share ONE source of truth. MAX_BUFFER_READ is 512
// because a PS=1 summary line (and some banners) can exceed 256 bytes; the
// frame queue must carry the full line, not just a 9-char OT frame, because
// processOT() also handles banners, '='-echoes and PS=1 summaries.
#ifndef MAX_BUFFER_READ
#define MAX_BUFFER_READ 512       //PS=1 summary lines can exceed 256 bytes
#endif
#ifndef MAX_BUFFER_WRITE
#define MAX_BUFFER_WRITE 128
#endif

typedef struct {
	uint16_t 	Statusflags = 0; // flag8 / flag8  Master and Slave Status flags. 
	uint8_t 	MasterStatus = 0; 
	uint8_t 	SlaveStatus = 0;
	float 		TSet = 0.0f; // f8.8  Control setpoint  ie CH  water temperature setpoint (°C)
	uint16_t	MasterConfigMemberIDcode = 0; 	// flag8 / u8  Master Configuration Flags /  Master MemberID Code 
	uint16_t	SlaveConfigMemberIDcode = 0; // flag8 / u8  Slave Configuration Flags /  Slave MemberID Code 
	uint16_t 	Command = 0; // u8 / u8  Remote Command 
	uint16_t 	ASFflags = 0; // / OEM-fault-code  flag8 / u8  Application-specific fault flags and OEM fault code 
	uint16_t 	RBPflags = 0; // flag8 / flag8  Remote boiler parameter transfer-enable & read/write flags 
	float 		CoolingControl = 0.0f; // f8.8  Cooling control signal (%) 
	float 		TsetCH2 = 0.0f; // f8.8  Control setpoint for 2e CH circuit (°C)
	float 		TrOverride = 0.0f; // f8.8  Remote override room setpoint 
	float 		TrOverride2 = 0.0f; // f8.8  Remote override room setpoint 2 (°C)
	uint16_t 	TSP = 0; // u8 / u8  Number of Transparent-Slave-Parameters supported by slave 
	uint16_t 	TSPindexTSPvalue = 0; // u8 / u8  Index number / Value of referred-to transparent slave parameter. 
	uint16_t 	FHBsize = 0; // u8 / u8  Size of Fault-History-Buffer supported by slave 
	uint16_t 	FHBindexFHBvalue = 0; // u8 / u8  Index number / Value of referred-to fault-history buffer entry. 
	float 		MaxRelModLevelSetting = 0.0f; // f8.8  Maximum relative modulation level setting (%) 
	uint16_t 	MaxCapacityMinModLevel = 0; // u8 / u8  Maximum boiler capacity (kW) / Minimum boiler modulation level(%) 
	float 		TrSet = 0.0f; // f8.8  Room Setpoint (°C)
	float 		RelModLevel = 0.0f; // f8.8  Relative Modulation Level (%) 
	float 		CHPressure = 0.0f; // f8.8  Water pressure in CH circuit  (bar) 
	float 		DHWFlowRate = 0.0f; // f8.8  Water flow rate in DHW circuit. (litres/minute) 
	uint16_t 	DayTime = 0; // special / u8  Day of Week and Time of Day 
	uint16_t 	Date = 0; // u8 / u8  Calendar date 
	uint16_t 	Year = 0; // u16  Calendar year 
	float 		TrSetCH2 = 0.0f; // f8.8  Room Setpoint for 2nd CH circuit (°C)
	float 		Tr = NAN; // f8.8  Room temperature (°C). NAN-init per TASK-522: distinguishes "never observed" from a real 0 °C reading. Consumers must isnan()-guard before arithmetic or display.
	float 		Tboiler = 0.0f; // f8.8  Boiler flow water temperature (°C)
	float 		Tdhw = 0.0f; // f8.8  DHW temperature (°C)
	float 		Toutside = 0.0f; // f8.8  Outside temperature (°C)
	float 		Tret = 0.0f; // f8.8  Return water temperature (°C)
	float 		Tsolarstorage = 0.0f; // f8.8  Solar storage temperature (°C)
	int16_t 	Tsolarcollector = 0; // s16  Solar collector temperature (°C)
	float 		TflowCH2 = 0.0f; // f8.8  Flow water temperature CH2 circuit (°C)
	float 		Tdhw2 = 0.0f; // f8.8  Domestic hot water temperature 2 (°C)
	int16_t 	Texhaust = 0; // s16  Boiler exhaust temperature (°C)
	float 		Theatexchanger = 0.0f; // f8.8  Heat Exchanger (°C)
	uint16_t	FanSpeed = 0; // u8 / u8  Fan Speed setpoint / actual (Hz)
	float 		ElectricalCurrentBurnerFlame = 0.0f; // f88 Electrical current through burner flame (µA)
	float 		TRoomCH2= 0.0f; // f88  Room Temperature for 2nd CH circuit ("°C)
	float 		RelativeHumidity = 0.0f; // f8.8 Relative Humidity (%)
	uint16_t 	TdhwSetUBTdhwSetLB = 0 ; // s8 / s8  DHW setpoint upper & lower bounds for adjustment  (°C)
	uint16_t 	MaxTSetUBMaxTSetLB = 0; // s8 / s8  Max CH water setpoint upper & lower bounds for adjustment  (°C)
	uint16_t	HcratioUBHcratioLB = 0; // s8 / s8  OTC heat curve ratio upper & lower bounds for adjustment  
	uint16_t	Remoteparameter4boundaries = 0; // s8 / s8  Remote parameter 4 upper & lower bounds for adjustment
	uint16_t	Remoteparameter5boundaries = 0; // s8 / s8  Remote parameter 5 upper & lower bounds for adjustment
	uint16_t	Remoteparameter6boundaries = 0; // s8 / s8  Remote parameter 6 upper & lower bounds for adjustment
	uint16_t	Remoteparameter7boundaries = 0; // s8 / s8  Remote parameter 7 upper & lower bounds for adjustment
	uint16_t	Remoteparameter8boundaries = 0; // s8 / s8  Remote parameter 8 upper & lower bounds for adjustment
	float 		TdhwSet = 0.0f; // f8.8  DHW setpoint (°C)    (Remote parameter 1)
	float 		MaxTSet = 0.0f; // f8.8  Max CH water setpoint (°C)  (Remote parameters 2)
	float 		Hcratio = 0.0f; // f8.8  OTC heat curve ratio (°C)  (Remote parameter 3)
	float 		Remoteparameter4 = 0.0f; // f8.8  Remote parameter 4
	float 		Remoteparameter5 = 0.0f; // f8.8  Remote parameter 5
	float 		Remoteparameter6 = 0.0f; // f8.8  Remote parameter 6
	float 		Remoteparameter7 = 0.0f; // f8.8  Remote parameter 7
	float 		Remoteparameter8 = 0.0f; // f8.8  Remote parameter 8

	//RF
	uint16_t	RFstrengthbatterylevel = 0; // u8/ u8 RF strength and battery level
	uint16_t 	OperatingMode_HC1_HC2_DHW = 0; // u8 / u8 Operating Mode HC1, HC2/ DHW

	//Brand identification (mandatory since v4.1)
	uint16_t	Brand = 0; // u8 / u8 Brand name index / character
	uint16_t	BrandVersion = 0; // u8 / u8 Brand version index / character
	uint16_t	BrandSerialNumber = 0; // u8 / u8 Brand serial number index / character

	//Counters
	uint16_t	CoolingOperationHours = 0; // u16 Cooling operation hours
	uint16_t	PowerCycles = 0; // u16 Power cycles

	//Electric Producer
	uint16_t 	ElectricityProducerStarts = 0; // u16 Electricity producer starts 
	uint16_t 	ElectricityProducerHours = 0; // u16 Electricity producer hours
	uint16_t 	ElectricityProduction = 0; // u16 Electricity production
	uint16_t 	CumulativeElectricityProduction = 0; // u16 Cumulative Electricity production
	
	//Solar Storage
	uint16_t 	SolarStorageStatus = 0;
	uint8_t 	SolarMasterStatus = 0;
	uint8_t 	SolarSlaveStatus = 0;	
	uint16_t	SolarStorageASFflags = 0;
	uint16_t	SolarStorageSlaveConfigMemberIDcode = 0;
	uint16_t	SolarStorageVersionType = 0;
	uint16_t 	SolarStorageTSP = 0;
	uint16_t	SolarStorageTSPindexTSPvalue = 0;
	uint16_t	SolarStorageFHBsize = 0;
	uint16_t	SolarStorageFHBindexFHBvalue = 0;

	//Ventilation/HeatRecovery Msgids
	uint16_t	StatusVH = 0;
	uint8_t 	MasterStatusVH = 0;
	uint8_t 	SlaveStatusVH = 0;
	uint16_t	ControlSetpointVH = 0;  //should be uint8_t
	uint16_t	ASFFaultCodeVH = 0;
	uint16_t	DiagnosticCodeVH = 0;
	uint16_t	ConfigMemberIDVH = 0;
	float		OpenthermVersionVH = 0.0f;
	uint16_t	VersionTypeVH = 0;
	uint16_t	RelativeVentilation = 0;
	uint16_t	RelativeHumidityExhaustAir = 0;
	uint16_t	CO2LevelExhaustAir = 0;
	float		SupplyInletTemperature = 0.0f;
	float		SupplyOutletTemperature = 0.0f;
	float		ExhaustInletTemperature = 0.0f;
	float		ExhaustOutletTemperature = 0.0f;
	uint16_t	ActualExhaustFanSpeed = 0;
	uint16_t 	ActualSupplyFanSpeed = 0;
	uint16_t	RemoteParameterSettingVH = 0;
	uint16_t	NominalVentilationValue = 0;
	uint16_t	TSPNumberVH = 0;
	uint16_t	TSPEntryVH = 0;
	uint16_t	FaultBufferSizeVH = 0;
	uint16_t	FaultBufferEntryVH = 0;

	//Statitics
	uint16_t 	BurnerUnsuccessfulStarts = 0;
	uint16_t	FlameSignalTooLow = 0;
	uint16_t 	RemoteOverrideFunction = 0; // flag8 / -  Function of manual and program changes in master and remote room setpoint. 
	uint16_t 	OEMDiagnosticCode = 0; // u16  OEM-specific diagnostic/service code 
	uint16_t 	BurnerStarts = 0; // u16  Number of starts burner 
	uint16_t 	CHPumpStarts = 0; // u16  Number of starts CH pump 
	uint16_t 	DHWPumpValveStarts = 0; // u16  Number of starts DHW pump/valve 
	uint16_t 	DHWBurnerStarts = 0; // u16  Number of starts burner during DHW mode 
	uint16_t 	BurnerOperationHours = 0; // u16  Number of hours that burner is in operation (i.e. flame on) 
	uint16_t 	CHPumpOperationHours = 0; // u16  Number of hours that CH pump has been running 
	uint16_t 	DHWPumpValveOperationHours = 0; // u16  Number of hours that DHW pump has been running or DHW valve has been opened 
	uint16_t 	DHWBurnerOperationHours = 0; // u16  Number of hours that burner is in operation during DHW mode 
	float 		OpenThermVersionMaster = 0.0f; // f8.8  The implemented version of the OpenTherm Protocol Specification in the master. 
	float 		OpenThermVersionSlave = 0.0f; // f8.8  The implemented version of the OpenTherm Protocol Specification in the slave. 
	uint16_t 	MasterVersion = 0; // u8 / u8  Master product version number and type 
	uint16_t 	SlaveVersion = 0; // u8 / u8  Slave product version number and type

	//Rehmea
	uint16_t	RemehadFdUcodes = 0; // u16 Remeha dF-/dU-codes
	uint16_t 	RemehaServicemessage = 0; // u16 Remeha Servicemessage
	uint16_t    RemehaDetectionConnectedSCU =0; // u16 Remeha detection connected SCU’s

	//errors
	uint16_t	error01 = 0;
	uint16_t	error02 = 0;
	uint16_t	error03 = 0;
	uint16_t	error04 = 0;
	uint16_t	errorBufferOverflow = 0;

} OTdataStruct;

static OTdataStruct OTcurrentSystemState;

// OT status bit helpers (prevent wrong-register bugs: flame is in slave byte, not master)
inline bool isFlameOn()   { return (OTcurrentSystemState.Statusflags & 0x08) != 0; }  // Slave bit 3

// Value type enum for OTlogStruct
enum OTValueType {
	OT_VALTYPE_NONE = 0,
	OT_VALTYPE_F88,      // float (f8.8)
	OT_VALTYPE_S16,      // signed 16-bit
	OT_VALTYPE_U16,      // unsigned 16-bit
	OT_VALTYPE_U8U8,     // two unsigned 8-bit values
	OT_VALTYPE_S8S8,     // two signed 8-bit values
	OT_VALTYPE_FLAG8,    // 8-bit flags
	OT_VALTYPE_FLAG8FLAG8, // two 8-bit flags
	OT_VALTYPE_STATUS,   // status flags (master/slave)
	OT_VALTYPE_DATETIME, // date or time
	OT_VALTYPE_SPECIAL   // special formatting
};

enum OTLibMessageType {
	/*  Master to Slave */
	OT_READ_DATA       = 0b000,
	OT_WRITE_DATA      = 0b001,
	OT_INVALID_DATA    = 0b010,
	OT_RESERVED        = 0b011,
	/* Slave to Master */
	OT_READ_ACK        = 0b100,
	OT_WRITE_ACK       = 0b101,
	OT_DATA_INVALID    = 0b110,
	OT_UNKNOWN_DATA_ID = 0b111
};

enum OTLibMessageID {
	OT_Statusflags, // flag8 / flag8  Master and Slave Status flags. 
	OT_TSet, // f8.8  Control setpoint  ie CH  water temperature setpoint (°C)
	OT_MasterConfigMemberIDcode, // flag8 / u8  Master Configuration Flags /  Master MemberID Code 
	OT_SlaveConfigMemberIDcode, // flag8 / u8  Slave Configuration Flags /  Slave MemberID Code 
	OT_Command, // u8 / u8  Remote Command 
	OT_ASFflags, // / OEM-fault-code  flag8 / u8  Application-specific fault flags and OEM fault code 
	OT_RBPflags, // flag8 / flag8  Remote boiler parameter transfer-enable & read/write flags 
	OT_CoolingControl, // f8.8  Cooling control signal (%) 
	OT_TsetCH2, // f8.8  Control setpoint for 2e CH circuit (°C)
	OT_TrOverride, // f8.8  Remote override room setpoint 
	OT_TSP, // u8 / u8  Number of Transparent-Slave-Parameters supported by slave 
	OT_TSPindexTSPvalue, // u8 / u8  Index number / Value of referred-to transparent slave parameter. 
	OT_FHBsize, // u8 / u8  Size of Fault-History-Buffer supported by slave 
	OT_FHBindexFHBvalue, // u8 / u8  Index number / Value of referred-to fault-history buffer entry. 
	OT_MaxRelModLevelSetting, // f8.8  Maximum relative modulation level setting (%) 
	OT_MaxCapacityMinModLevel, // u8 / u8  Maximum boiler capacity (kW) / Minimum boiler modulation level(%) 
	OT_TrSet, // f8.8  Room Setpoint (°C)
	OT_RelModLevel, // f8.8  Relative Modulation Level (%) 
	OT_CHPressure, // f8.8  Water pressure in CH circuit  (bar) 
	OT_DHWFlowRate, // f8.8  Water flow rate in DHW circuit. (litres/minute) 
	OT_DayTime, // special / u8  Day of Week and Time of Day 
	OT_Date, // u8 / u8  Calendar date 
	OT_Year, // u16  Calendar year 
	OT_TrSetCH2, // f8.8  Room Setpoint for 2nd CH circuit (°C)
	OT_Tr, // f8.8  Room temperature (°C)
	OT_Tboiler, // f8.8  Boiler flow water temperature (°C)
	OT_Tdhw, // f8.8  DHW temperature (°C)
	OT_Toutside, // f8.8  Outside temperature (°C)
	OT_Tret, // f8.8  Return water temperature (°C)
	OT_Tsolarstorage, // f8.8  Solar storage temperature (°C)
	OT_Tsolarcollector, // s16  Solar collector temperature (°C)
	OT_TflowCH2, // f8.8  Flow water temperature CH2 circuit (°C)
	OT_Tdhw2, // f8.8  Domestic hot water temperature 2 (°C)
	OT_Texhaust, // s16  Boiler exhaust temperature (°C)
	OT_Theatexchanger, // f8.8 Heat exchanger temperature (°C)
	OT_FanSpeed = 35, // u8 / u8  Fan Speed setpoint / actual (Hz)
	OT_ElectricalCurrentBurnerFlame, // f88 Electrical current through burner flame (µA)
	OT_TRoomCH2, // f88  Room Temperature for 2nd CH circuit ("°C)
	OT_RelativeHumidity, // f8.8 Relative Humidity (%)
	OT_TrOverride2 = 39, // f8.8  Remote override room setpoint 2 (°C)
	OT_TdhwSetUBTdhwSetLB = 48, // s8 / s8  DHW setpoint upper & lower bounds for adjustment  (°C)
	OT_MaxTSetUBMaxTSetLB, // s8 / s8  Max CH water setpoint upper & lower bounds for adjustment  (°C)
	OT_HcratioUBHcratioLB, // s8 / s8  OTC heat curve ratio upper & lower bounds for adjustment  
	OT_Remoteparameter4boundaries, // s8 / s8  Remote Parameter ratio upper & lower bounds for adjustment
	OT_Remoteparameter5boundaries, // s8 / s8  Remote Parameter upper & lower bounds for adjustment
	OT_Remoteparameter6boundaries, // s8 / s8  Remote Parameter upper & lower bounds for adjustment
	OT_Remoteparameter7boundaries, // s8 / s8  Remote Parameter upper & lower bounds for adjustment
	OT_Remoteparameter8boundaries, // s8 / s8  Remote Parameter upper & lower bounds for adjustment
	OT_TdhwSet = 56, // f8.8  DHW setpoint (°C)    (Remote parameter 1)
	OT_MaxTSet, // f8.8  Max CH water setpoint (°C)  (Remote parameters 2)
	OT_Hcratio, // f8.8  OTC heat curve ratio (°C)  (Remote parameter 3)
	OT_Remoteparameter4, // f8.8  Remote parameter 4 (°C)  (Remote parameter 4)
	OT_Remoteparameter5, // f8.8  Remote parameter 5 (°C)  (Remote parameter 5)
	OT_Remoteparameter6, // f8.8  Remote parameter 6 (°C)  (Remote parameter 6)
	OT_Remoteparameter7, // f8.8  Remote parameter 7 (°C)  (Remote parameter 7)
	OT_Remoteparameter8, // f8.8  Remote parameter 8 (°C)  (Remote parameter 8)
	OT_StatusVH = 70, // flag8 / flag8 Status Ventilation/Heat recovery
	OT_ControlSetpointVH, // u8 Control setpoint V/H
	OT_ASFFaultCodeVH, // flag8 / u8 Aplication Specific Fault Flags/Code V/H
	OT_DiagnosticCodeVH, // u16 Diagnostic Code V/H
	OT_ConfigMemberIDVH, // flag8 / u8 Config/Member ID V/H
	OT_OpenthermVersionVH, // f8.8 OpenTherm Version V/H
	OT_VersionTypeVH,	// u8 / u8 Version & Type V/H
	OT_RelativeVentilation, // u8 Relative Ventilation (%)
	OT_RelativeHumidityExhaustAir, // LB u8 Relative Humidity Exhaust Air (%), HB reserved
	OT_CO2LevelExhaustAir, // u16 CO2 Level (ppm)
 	OT_SupplyInletTemperature,	// f8.8 Supply Inlet Temperature (°C)
 	OT_SupplyOutletTemperature, // f8.8 Supply Outlet Temperature(°C)
 	OT_ExhaustInletTemperature, // f8.8 Exhaust Inlet Temperature (°C)
 	OT_ExhaustOutletTemperature, // f8.8 Exhaust Outlet Temperature (°C)
	OT_ActualExhaustFanSpeed, // u16 Actual Exhaust Fan Speed (rpm)
	OT_ActualSupplyFanSpeed, // u16 Actual Supply Fan Speed (rpm) 
	OT_RemoteParameterSettingVH, // flag8 / flag8 Remote Parameter Setting V/H
	OT_NominalVentilationValue, // u8 Nominal Ventilation Value
	OT_TSPNumberVH, // u8 / u8 TSP Number V/H
	OT_TSPEntryVH,	// u8 / u8 TSP Entry V/H
	OT_FaultBufferSizeVH, // u8 / u8 Fault Buffer Size V/H
	OT_FaultBufferEntryVH,	// u8 / u8 Fault Buffer Entry V/H
	OT_Brand = 93, // u8 / u8 Brand name (index/char)
	OT_BrandVersion, // u8 / u8 Brand version (index/char)
	OT_BrandSerialNumber, // u8 / u8 Brand serial number (index/char)
	OT_CoolingOperationHours, // u16 Cooling operation hours
	OT_PowerCycles, // u16 Power cycles
	OT_RFstrengthbatterylevel=98, // special RF sensor status information
	OT_OperatingMode_HC1_HC2_DHW, // special Remote Override Operating Mode (Heating/DHW)
	OT_RemoteOverrideFunction, // flag8 / -  Function of manual and program changes in master and remote room setpoint. 
	OT_SolarStorageMaster,	// flag8 / flag8  Solar Storage  Master flags.
	OT_SolarStorageASFflags, // flag8 / u8 / Solar Storage OEM-fault-code  flag8 / u8  Application-specific fault flags and OEM fault code 
	OT_SolarStorageSlaveConfigMemberIDcode, // flag8 / u8  Solar Storage Master Configuration Flags /  Master MemberID Code 
	OT_SolarStorageVersionType, // u8 / u8 / Solar Storage product version number and type
	OT_SolarStorageTSP,	// u8 / u8 / Solar Storage Number of Transparent-Slave-Parameters supported
	OT_SolarStorageTSPindexTSPvalue, // u8 / u8 / Solar Storage Index number / Value of referred-to transparent slave parameter
	OT_SolarStorageFHBsize, // u8 /u8 / Solar Storage Size of Fault-History-Buffer supported by slave
	OT_SolarStorageFHBindexFHBvalue, // u8 /u8 / Solar Storage Index number / Value of referred-to fault-history buffer entry
	OT_ElectricityProducerStarts, // u16 Electricity producer starts
	OT_ElectricityProducerHours, //u16 Electricity producer hours
	OT_ElectricityProduction, //u16 Electricity production
	OT_CumulativeElectricityProduction, // u16 Cumulative Electricity production
	OT_BurnerUnsuccessfulStarts, // u16 Number of Un-successful burner starts 
	OT_FlameSignalTooLow, //u16 Number of times flame signal too low
	OT_OEMDiagnosticCode, // u16  OEM-specific diagnostic/service code 
	OT_BurnerStarts, // u16  Number of starts burner 
	OT_CHPumpStarts, // u16  Number of starts CH pump 
	OT_DHWPumpValveStarts, // u16  Number of starts DHW pump/valve 
	OT_DHWBurnerStarts, // u16  Number of starts burner during DHW mode 
	OT_BurnerOperationHours, // u16  Number of hours that burner is in operation (i.e. flame on) 
	OT_CHPumpOperationHours, // u16  Number of hours that CH pump has been running 
	OT_DHWPumpValveOperationHours, // u16  Number of hours that DHW pump has been running or DHW valve has been opened 
	OT_DHWBurnerOperationHours, // u16  Number of hours that burner is in operation during DHW mode 
	OT_OpenThermVersionMaster, // f8.8  The implemented version of the OpenTherm Protocol Specification in the master. 
	OT_OpenThermVersionSlave, // f8.8  The implemented version of the OpenTherm Protocol Specification in the slave. 
	OT_MasterVersion, // u8 / u8  Master product version number and type 
	OT_SlaveVersion, // u8 / u8  Slave product version number and type
	// Explicit: ids 128-130 are unassigned OEM space (OTmap[] holds empty
	// placeholders there). Without the =131 these three would fall on 128/129/130,
	// three below their real ids, so MsgIDs 131-133 decoded as "Unknown message"
	// while 128-130 produced label-less output. Numbering per
	// docs/opentherm specification/New OT data-ids.txt. (TASK-1068)
	OT_RemehadFdUcodes = 131, // u8 / u8 Remeha dF-/dU-codes
	OT_RemehaServicemessage, // u8 / u8 Remeha Servicemessage
	OT_RemehaDetectionConnectedSCU, // u8 / u8 Remeha detection connected SCU’s
};
	enum OTtype_t { ot_f88, ot_s16, ot_s8s8, ot_u16, ot_u8u8, ot_flag8, ot_flag8flag8, ot_special, ot_flag8u8, ot_u8, ot_undef}; 
 	enum OTmsgcmd_t { OT_READ, OT_WRITE, OT_RW, OT_UNDEF };
	
	struct OTlookup_t
    {
        int id;
        OTmsgcmd_t msgcmd;
        OTtype_t type;
        const char* label;
        const char* friendlyname;
        const char* unit;
        bool bSlaveEchoesValue;  // ADR-097: false = slave Write-Ack data byte is per-spec undefined; suppress /boiler publication. Default true.
    };

	OTlookup_t OTlookupitem;

    const OTlookup_t OTmap[] PROGMEM = {
        {   0, OT_READ  , ot_flag8flag8,	"Status", "Master and Slave status", "" , true },
        {   1, OT_WRITE , ot_f88,        	"TSet", "Control setpoint", "°C" , false},
        {   2, OT_WRITE , ot_flag8u8,    	"MasterConfigMemberIDcode", "Master Config / Member ID", "" , true },
        {   3, OT_READ  , ot_flag8u8,    	"SlaveConfigMemberIDcode", "Slave Config / Member ID", "" , true },
        {   4, OT_WRITE , ot_u8u8,       	"Command", "Command-Code", "" , true },
		{   5, OT_READ  , ot_flag8u8,    	"ASFflags", "Application-specific fault", "" , true },
		{   6, OT_READ  , ot_flag8flag8,    "RBPflags", "Remote-parameter flags", "" , true },
		{   7, OT_WRITE , ot_f88,        	"CoolingControl", "Cooling control signal", "%" , false},
		{   8, OT_WRITE , ot_f88,        	"TsetCH2", "Control setpoint for 2e CH circuit", "°C" , false},
		{   9, OT_READ  , ot_f88,        	"TrOverride", "Remote override room setpoint", "°C" , true },
		{  10, OT_READ  , ot_u8u8,       	"TSP", "Number of TSPs", "" , true },
		{  11, OT_RW    , ot_u8u8,       	"TSPindexTSPvalue", "Index number / Value of referred-to transparent slave parameter", "" , true },
		{  12, OT_READ  , ot_u8u8,       	"FHBsize", "Size of Fault-History-Buffer supported by slave", "" , true },
		{  13, OT_READ  , ot_u8u8,       	"FHBindexFHBvalue", "Index number / Value of referred-to fault-history buffer entry", "" , true },
		{  14, OT_WRITE , ot_f88,        	"MaxRelModLevelSetting", "Maximum relative modulation level setting", "%" , false},
		{  15, OT_READ  , ot_u8u8,       	"MaxCapacityMinModLevel", "Maximum boiler capacity (kW) / Minimum boiler modulation level(%)", "kW/%" , true },
		{  16, OT_WRITE , ot_f88,        	"TrSet", "Room Setpoint", "°C" , false},
		{  17, OT_READ  , ot_f88,        	"RelModLevel", "Relative Modulation Level", "%" , true },
		{  18, OT_READ  , ot_f88,        	"CHPressure", "CH water pressure", "bar" , true },
		{  19, OT_READ  , ot_f88,        	"DHWFlowRate", "DHW flow rate", "L/min" , true },
		{  20, OT_RW    , ot_special,    	"DayTime", "Day of Week and Time of Day", "" , true },
		{  21, OT_RW    , ot_u8u8,       	"Date", "Calendar date ", "" , true },
		{  22, OT_RW    , ot_u16,        	"Year", "Calendar year", "" , true },
		{  23, OT_WRITE , ot_f88,        	"TrSetCH2", "Room Setpoint CH2", "°C" , false},
		{  24, OT_WRITE , ot_f88,        	"Tr", "Room Temperature", "°C" , false},
		{  25, OT_READ  , ot_f88,        	"Tboiler", "Boiler water temperature", "°C" , true },
		{  26, OT_READ  , ot_f88,        	"Tdhw", "DHW temperature", "°C" , true },
		{  27, OT_RW    , ot_f88,        	"Toutside", "Outside temperature", "°C" , true },
		{  28, OT_READ  , ot_f88,        	"Tret", "Return water temperature", "°C" , true },
		{  29, OT_READ  , ot_f88,        	"Tsolarstorage", "Solar storage temperature", "°C" , true },
		{  30, OT_READ  , ot_s16,        	"Tsolarcollector", "Solar collector temperature", "°C" , true },
		{  31, OT_READ  , ot_f88,        	"TflowCH2", "Flow water temperature CH2", "°C" , true },
		{  32, OT_READ  , ot_f88,        	"Tdhw2", "DHW2 temperature", "°C" , true },
		{  33, OT_READ  , ot_s16,        	"Texhaust", "Exhaust temperature", "°C" , true },
		{  34, OT_READ  , ot_f88, 	 	 	"Theatexchanger", "Boiler heat exchanger temperature", "°C" , true },
		{  35, OT_READ  , ot_u8u8,	 	 	"FanSpeed", "Boiler fan speed and setpoint", "Hz" , true },
		{  36, OT_READ  , ot_f88, 			"ElectricalCurrentBurnerFlame", "Electrical current through burner flame", "µA" , true },
		{  37, OT_WRITE , ot_f88, 			"TRoomCH2", "Room temperature for 2nd CH circuit", "°C" , false},
		{  38, OT_RW    , ot_f88, 			"RelativeHumidity", "Relative Humidity", "%" }, // OTv4.2 spec §5.3: f8.8 combined (−128.00–+127.996 %); some early Remeha docs described this as u8/u8 but the authoritative v4.2 spec uses f8.8
		{  39, OT_READ  , ot_f88, 			"TrOverride2", "Remote override room setpoint 2", "°C" , true },
		{  40, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  41, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  42, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  43, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  44, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  45, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  46, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  47, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  48, OT_READ  , ot_s8s8,        	"TdhwSetUBTdhwSetLB", "DHW setpoint upper & lower bounds for adjustment", "°C" , true },
		{  49, OT_READ  , ot_s8s8,        	"MaxTSetUBMaxTSetLB", "Max CH water setpoint upper & lower bounds for adjustment", "°C" , true },
		{  50, OT_READ  , ot_s8s8,        	"HcratioUBHcratioLB", "OTC heat curve ratio upper & lower bounds for adjustment", "°C" , true },
		{  51, OT_READ  , ot_s8s8, 		  	"Remoteparameter4boundaries", "Remote parameter 4 boundaries", "" , true },
		{  52, OT_READ  , ot_s8s8, 		  	"Remoteparameter5boundaries", "Remote parameter 5 boundaries", "" , true },
		{  53, OT_READ  , ot_s8s8, 		  	"Remoteparameter6boundaries", "Remote parameter 6 boundaries", "" , true },
		{  54, OT_READ  , ot_s8s8, 		  	"Remoteparameter7boundaries", "Remote parameter 7 boundaries", "" , true },
		{  55, OT_READ  , ot_s8s8, 		  	"Remoteparameter8boundaries", "Remote parameter 8 boundaries", "" , true },
		{  56, OT_RW    , ot_f88,         	"TdhwSet", "DHW setpoint", "°C" , true },
		{  57, OT_RW    , ot_f88,         	"MaxTSet", "Max CH water setpoint", "°C" , true },
		{  58, OT_RW    , ot_f88,         	"Hcratio", "OTC heat curve ratio", "°C" , true },
		{  59, OT_RW 	, ot_f88, 		  	"Remoteparameter4", "Remote parameter 4", "" , true },
		{  60, OT_RW 	, ot_f88,         	"Remoteparameter5", "Remote parameter 5", "" , true },
		{  61, OT_RW 	, ot_f88,         	"Remoteparameter6", "Remote parameter 6", "" , true },
		{  62, OT_RW 	, ot_f88,         	"Remoteparameter7", "Remote parameter 7", "" , true },
		{  63, OT_RW 	, ot_f88,         	"Remoteparameter8", "Remote parameter 8", "" , true },
		{  64, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  65, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  66, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  67, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  68, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  69, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  70, OT_READ  , ot_flag8flag8,  	"StatusVH", "Status Ventilation/Heat recovery", "" , true },
		{  71, OT_WRITE , ot_u8, 			"ControlSetpointVH", "Control setpoint V/H", "%" , false},
		{  72, OT_READ  , ot_flag8u8, 		"ASFFaultCodeVH", "Application-specific Fault Flags/Code V/H", "" , true },
		{  73, OT_READ  , ot_u16,		 	"DiagnosticCodeVH", "Diagnostic code V/H", "" , true },
		{  74, OT_READ  , ot_flag8u8,		"ConfigMemberIDVH", "Config/Member ID V/H", "" , true },
		{  75, OT_READ  , ot_f88, 			"OpenthermVersionVH", "OpenTherm version V/H", "" , true },
		{  76, OT_READ  , ot_u8u8, 			"VersionTypeVH", "Product version & type V/H", "" , true },
		{  77, OT_READ  , ot_u8, 			"RelativeVentilation", "Relative ventilation", "%" , true },
		{  78, OT_RW    , ot_u8, 			"RelativeHumidityExhaustAir", "Relative humidity exhaust air", "%" , true },
		{  79, OT_RW    , ot_u16, 			"CO2LevelExhaustAir", "CO2 level exhaust air", "ppm" , true },
 		{  80, OT_READ  , ot_f88, 			"SupplyInletTemperature", "Supply inlet temperature", "°C" , true },
 		{  81, OT_READ  , ot_f88, 			"SupplyOutletTemperature", "Supply outlet temperature", "°C" , true },
 		{  82, OT_READ  , ot_f88, 			"ExhaustInletTemperature", "Exhaust inlet temperature", "°C" , true },
 		{  83, OT_READ  , ot_f88, 			"ExhaustOutletTemperature", "Exhaust outlet temperature", "°C" , true },
		{  84, OT_READ  , ot_u16, 			"ActualExhaustFanSpeed", "Actual exhaust fan speed", "rpm" , true },
		{  85, OT_READ  , ot_u16, 			"ActualSupplyFanSpeed", "Actual supply fan speed", "rpm" , true },
		{  86, OT_READ  , ot_flag8flag8, 	"RemoteParameterSettingVH", "Remote Parameter Setting V/H", "" , true },
		{  87, OT_RW 	, ot_u8, 			"NominalVentilationValue", "Nominal Ventilation Value", "%" , true },
		{  88, OT_READ  , ot_u8u8, 			"TSPNumberVH", "TSP Number V/H", "" , true },
		{  89, OT_RW    , ot_u8u8, 			"TSPEntryVH", "TSP setting V/H", "" , true },
		{  90, OT_READ  , ot_u8u8, 			"FaultBufferSizeVH", "Fault Buffer Size V/H", "" , true },
		{  91, OT_READ  , ot_u8u8, 			"FaultBufferEntryVH", "Fault Buffer Entry V/H", "" , true },
		{  92, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{  93, OT_READ  , ot_u8u8, 			"Brand", "Boiler brand name (index/char)", "" , true },
		{  94, OT_READ  , ot_u8u8, 			"BrandVersion", "Boiler brand version (index/char)", "" , true },
		{  95, OT_READ  , ot_u8u8, 			"BrandSerialNumber", "Boiler brand serial number (index/char)", "" , true },
		{  96, OT_RW    , ot_u16, 			"CoolingOperationHours", "Cooling operation hours", "hrs" , true },
		{  97, OT_RW    , ot_u16, 			"PowerCycles", "Power cycles", "" , true },
		{  98, OT_WRITE , ot_special, 		"RFstrengthbatterylevel", "RF sensor status information", "" , false},
		{  99, OT_RW    , ot_special, 		"OperatingMode_HC1_HC2_DHW", "Remote Override Operating Mode (Heating/DHW)", "" , true },
		{ 100, OT_READ  , ot_flag8,       	"RoomRemoteOverrideFunction", "Function of manual and program changes in master and remote room setpoint.", "" , true },
		{ 101, OT_READ  , ot_flag8flag8, 	"SolarStorageMaster", "Solar Storage Master mode", "" , true },
		{ 102, OT_READ  , ot_flag8u8,    	"SolarStorageASFflags", "Solar Storage Application-specific flags and OEM fault", "" , true },
        { 103, OT_READ  , ot_flag8u8,    	"SolarStorageSlaveConfigMemberIDcode", "Solar Storage Slave Config / Member ID", "" , true },
		{ 104, OT_READ  , ot_u8u8,        	"SolarStorageVersionType", "Solar Storage product version number and type", "" , true },
		{ 105, OT_READ  , ot_u8u8,       	"SolarStorageTSP", "Solar Storage Number of Transparent-Slave-Parameters supported", "" , true },
		{ 106, OT_RW    , ot_u8u8,       	"SolarStorageTSPindexTSPvalue", "Solar Storage Index number / Value of referred-to transparent slave parameter", "" , true },
		{ 107, OT_READ  , ot_u8u8,       	"SolarStorageFHBsize", "Solar Storage Size of Fault-History-Buffer supported by slave", "" , true },
		{ 108, OT_READ  , ot_u8u8,       	"SolarStorageFHBindexFHBvalue", "Solar Storage Index number / Value of referred-to fault-history buffer entry", "" , true },
		{ 109, OT_RW    , ot_u16, 			"ElectricityProducerStarts", "Electricity producer starts", "" , true },
		{ 110, OT_RW    , ot_u16, 			"ElectricityProducerHours", "Electricity producer hours", "" , true },
		{ 111, OT_READ  , ot_u16, 			"ElectricityProduction", "Electricity production", "" , true },
		{ 112, OT_RW    , ot_u16, 			"CumulativeElectricityProduction", "Cumulative Electricity production", "" , true },
		{ 113, OT_RW    , ot_u16,         	"BurnerUnsuccessfulStarts", "Unsuccessful burner starts", "" , true },
		{ 114, OT_RW    , ot_u16,         	"FlameSignalTooLow", "Flame signal too low count", "" , true },
		{ 115, OT_READ  , ot_u16,         	"OEMDiagnosticCode", "OEM-specific diagnostic/service code", "" , true },
		{ 116, OT_RW    , ot_u16,         	"BurnerStarts", "Burner starts", "" , true },
		{ 117, OT_RW    , ot_u16,         	"CHPumpStarts", "CH pump starts", "" , true },
		{ 118, OT_RW    , ot_u16,         	"DHWPumpValveStarts", "DHW pump/valve starts", "" , true },
		{ 119, OT_RW    , ot_u16,         	"DHWBurnerStarts", "DHW burner starts", "" , true },
		{ 120, OT_RW    , ot_u16,         	"BurnerOperationHours", "Burner operation hours", "hrs" , true },
		{ 121, OT_RW    , ot_u16,         	"CHPumpOperationHours", "CH pump operation hours", "hrs" , true },
		{ 122, OT_RW    , ot_u16,         	"DHWPumpValveOperationHours", "DHW pump/valve operation hours", "hrs" , true },
		{ 123, OT_RW    , ot_u16,         	"DHWBurnerOperationHours", "DHW burner operation hours", "hrs" , true },
		{ 124, OT_WRITE , ot_f88,			"OpenThermVersionMaster", "Master Version OpenTherm Protocol Specification", "" , true },
		{ 125, OT_READ  , ot_f88,			"OpenThermVersionSlave", "Slave Version OpenTherm Protocol Specification", "" , true },
		{ 126, OT_WRITE , ot_u8u8,			"MasterVersion", "Master product version number and type", "" , true },
		{ 127, OT_READ  , ot_u8u8,			"SlaveVersion", "Slave product version number and type", "" , true },
		{ 128, OT_UNDEF , ot_undef,			"", "", "" , true },
		{ 129, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{ 130, OT_UNDEF , ot_undef, 		"", "", "" , true },
		{ 131, OT_RW 	, ot_u8u8, 			"RemehadFdUcodes", "Remeha dF-/dU-codes", "" , true },
		{ 132, OT_READ 	, ot_u8u8, 			"RemehaServicemessage", "Remeha Servicemessage", "" , true },
		{ 133, OT_READ 	, ot_u8u8, 			"RemehaDetectionConnectedSCU", "Remeha detection connected SCU’s", "" , true },
		// all data ids are not defined above are resevered for future use
		// A foney id is used for sensors on GPIO ports, 
 		// 245 for counter and 
 		// 246 for Dallas temperature sensors
	};

#define OT_MSGID_MAX 133

// Global arrays defined in OTGW-Core.ino (extern declarations here to avoid ODR violations).
// Definitions in headers cause duplicate-symbol linker errors in any multi-TU build.
// Arduino merges all .ino files into one .cpp so it happens to work, but the correct
// pattern is extern declaration in the header + a single definition in one .ino file. (ADR-044)
extern uint32_t mqttlastsent[];            // packed throttle state for OT msgids 0-127: bits31-16=last u16 value, bits15-0=seconds-since-boot
extern uint16_t mqttlastsentstatusbit[16]; // per-bit publish timers for OT_Statusflags (slots 0-7=master, 8-15=slave)
extern bool     mqttPublishAllowed;        // MQTT interval gate — managed via OTPublishGate, checked in sendMQTTData
uint16_t getMsgLastUpdated(uint8_t msgId); // rolling seconds-since-boot for REST last-updated fields (0 when unseen)
void scheduleRBPFlagsRepublish(uint32_t delayMs);  // TASK-3580: re-send the cached ID 6 flags after delayMs
void serviceRBPFlagsRepublish();                   // TASK-3580: loop side, from doTaskEvery1s()
void serviceDeferredOTlines();                     // TASK-3578: loop side, from drainOTFrameQueue()
void requestMQTTRepublishAll();            // reset MQTT publish eligibility so next observed values publish as first-seen again (loop task only)
void queueMQTTRepublishAll();              // any task: ask loop() to run requestMQTTRepublishAll() between frames (TASK-1176)
void handlePendingMQTTRepublish();         // loop(): apply a queued republish reset
void requestMQTTStatusRepublish();         // force the next observed master/slave status frames to republish
void confirmMQTTPublishSlot();             // confirm pending throttle slot update after successful MQTT publish
void confirmMQTTPublishBitSlot();          // confirm pending status-bit slot update after successful MQTT publish
void confirmMQTTPublishByteSlot();         // confirm pending status-byte slot update after successful MQTT publish

// processOT — parse one OT frame and update state. suppressOutput=true skips
// per-frame MQTT publish and the auto-leave-PS heuristic while still running
// state updates, decoded value publishing, and connected-state flag writes.
// Used by OT-direct bridgeFrameToParser() during PS=1 (TASK-293).
// localAnswer=true marks a frame the gateway made itself (queue source
// OTFRAME_SRC_OTDIRECT_LOCAL): it neither sets nor retracts a
// boiler-unsupported verdict (TASK-1086).
void processOT(const char *buf, int len, bool suppressOutput = false, bool localAnswer = false, bool replayed = false);

// ===== ADR-123 Phase-1 concurrency foundation (TASK-865.5) ================
//
// 1) OT-frame producer/consumer queue. The two frame sources (PIC serial via
//    dispatchOTGWInputLine(), and OTDirect via bridgeFrameToParser()) no longer
//    call processOT() inline; instead they enqueue the raw line as an OTFrameMsg
//    and a single consumer in loop() dequeues + calls processOT(). The queue
//    copies by value (FreeRTOS), so no mutex is needed for the frame flow and
//    FIFO order is preserved (byte-identical OT-log/MQTT output).
//
//    Why line[MAX_BUFFER_READ] and not [10]: processOT() is fed the FULL PIC
//    line, not only 9-char OT frames — banners, '='-command-echoes and PS=1
//    summaries (>256 bytes) all route through its else-if branches and produce
//    observable output. A 9-char item would truncate them and break
//    byte-identical replay. (Spec said line[10]; primary-source evidence at
//    OTGW-Core.ino dispatchOTGWInputLine/processOT overrides it. Documented in
//    the TASK-865.5 single-writer-map appendix.)
//
//    POD by contract (static_assert trivially_copyable) so xQueueSend can copy
//    it byte-for-byte. The producer MUST null-terminate line[len] before
//    enqueue: processOT()'s non-OT branches use strstr/strchr/strcasecmp_P,
//    which read until a terminator.
// Frame source: which producer enqueued the line. The consumer applies
// PIC-specific loop-side side-effects (LED blink + ser2net 25238 mirror) ONLY
// for PIC-sourced frames — OTDirect already mirrors producer-side via
// otDirectBridgeWriteLine(), so mirroring it again in the consumer would
// double-emit to 25238. (TASK-865.6: side-effects moved off the PIC task.)
// OTFRAME_SRC_OTDIRECT_LOCAL is an OTDirect frame the gateway made itself
// instead of receiving it from a boiler; bridgeFrameToParser() picks it and
// processOT() does not count such a frame as boiler evidence (TASK-1086).
enum OTFrameSource : uint8_t {
  OTFRAME_SRC_PIC      = 0,   // PIC UART line (dispatchOTGWInputLine / PIC task)
  OTFRAME_SRC_OTDIRECT = 1,   // OTDirect bridged frame (bridgeFrameToParser)
  OTFRAME_SRC_OTDIRECT_LOCAL = 2,   // OTDirect answer made by the gateway itself (bridgeFrameToParser)
  OTFRAME_SRC_REPLAY   = 3,   // line the /otgw_simulation.log replay injects (dispatchOTGWInputLine)
};

struct OTFrameMsg {
  char     line[MAX_BUFFER_READ];  // null-terminated raw PIC/OTDirect line
  uint16_t len;                    // payload length (excludes terminator); up to 511
  bool     suppressOutput;         // PIC path: false; OTDirect path: otHideReports
  uint8_t  source;                 // OTFrameSource: who produced this line
  uint32_t idealMs;                // replay: the line's ideal dispatch time (millis()), 0 = when processed (TASK-2901)
};
// TASK-2901: the ideal time of the frame processOT() is decoding now (0 = live frame); set by drainOTFrameQueue().
extern uint32_t otFrameIdealMs;
static_assert(std::is_trivially_copyable<OTFrameMsg>::value,
              "OTFrameMsg must be trivially copyable for value-copy FreeRTOS queue");

// Created once in setup() (ADR-044). Depth 16 of 512-byte items (~8 KB SRAM):
// the producer and consumer are co-resident in one loop iteration in Phase 1,
// so the queue is effectively pass-through and cannot accumulate beyond a
// single drain cycle. Sized so it never fills under the per-poll burst.
#define OT_FRAME_QUEUE_DEPTH 16
extern PlatformQueue otFrameQueue;      // OTFrameMsg producer->consumer queue
extern PlatformMutex otStateMutex;      // guards the decoded OTGWState snapshot

// TASK-1137: OT-bus liveness re-evaluation trigger. The 30 s window that turns
// "heard recently" into "gone" has to be evaluated when NO frame arrives — that
// is the one case a liveness timeout exists for — so evaluateOTBusLiveness() is
// called both from processOT() and from the periodic tick in loop().
// Prototyped here because the sketch file is concatenated first and its
// doTaskEvery3s() calls the function defined later in OTGW-Core.ino.
enum class OTBusLivenessTrigger : uint8_t {
  FirstFrame,  // very first frame after boot: publish all three unconditionally
  Frame,       // a frame arrived: full evaluation, may raise or lower
  Tick,        // periodic re-evaluation, no frame: may only lower
};

void evaluateOTBusLiveness(OTBusLivenessTrigger trigger);

// enqueueOTFrame — producer-side helper. Copies up to MAX_BUFFER_READ-1 bytes,
// null-terminates, and sends by value. Returns false on a full queue (counted
// as a diagnostic drop; never falls back to inline processOT, which would
// reorder the FIFO). source tags the producer so the consumer can apply
// PIC-only side-effects. The ONLY call sites are the frame producers
// (the PIC task / dispatchOTGWInputLine, bridgeFrameToParser) — enforced by evaluate.py.
bool enqueueOTFrame(const char *buf, size_t len, bool suppressOutput,
                    uint8_t source = OTFRAME_SRC_PIC);

// drainOTFrameQueue — consumer-side. Dequeues every pending OTFrameMsg and
// calls processOT() under the OTStateLock (writer side). Runs in loop()
// context (NOT inside doBackgroundTasks(), which re-enters via doAutoConfigure's
// file-reading loop). seq6 lifts the producer into a FreeRTOS task; the consumer
// stays here.
void drainOTFrameQueue();

// 2) OTGWState snapshot mutex + RAII lock. processOT() (the cross-task writer)
//    and restAPI.ino readers acquire OTStateLock around their access to the
//    decoded snapshot (OTcurrentSystemState, state.otBus.*, state.sat.*). The
//    lock is NON-RECURSIVE: a single call chain must never take it twice. It is
//    held at exactly one writer site (the consumer's processOT() call) and at
//    reader sites in restAPI.ino — never nested. Mirrors
//    MQTTAutoConfigSessionLock (MQTTstuff.ino). A null mutex (failed create)
//    degrades to no-op (unprotected) rather than deadlocked.
// TASK-879: request-thread (async_tcp) readers MUST pass a bounded timeout, never
// the default 0 (== portMAX_DELAY, wait forever). The loop-task writer (processOT)
// holds otStateMutex across per-frame I/O, so an unbounded wait on the async_tcp
// task can wedge the WDT-subscribed service task and stall every HTTP request.
#define OT_STATE_READ_LOCK_MS 100   // bounded acquire for async REST readers
struct OTStateLock {
  bool locked = false;
  explicit OTStateLock(uint32_t timeoutMs = 0) {
    locked = platformMutexLock(otStateMutex, timeoutMs);
  }
  ~OTStateLock() {
    if (locked) platformMutexUnlock(otStateMutex);
  }
  OTStateLock(const OTStateLock&) = delete;
  OTStateLock& operator=(const OTStateLock&) = delete;
};

// ===== ADR-123 Phase-1 PIC-UART dedicated task (TASK-865.6) ================
//
// The PIC UART (OTGWSerial) moves onto a dedicated FreeRTOS task pinned to the
// application core. The task is the SOLE owner of runtime byte I/O on the UART:
// every .read()/.write()/.available()/.availableForWrite()/.flush() at runtime
// lives inside picSerialDrainOnce() / picSerialPumpUpgrade() / picSerialFlushRx()
// (all in OTGW-Core.ino). This drains the RX FIFO regardless of network load,
// so a burst of HTTP/MQTT work can no longer stall the reader into a Serial
// Buffer Overflow — which is why the old 4-lines-per-call bound (kMaxLinesPerDrain,
// TASK-671) is deleted.
//
// Split of responsibilities (keeps OTGWState single-writer, no hot-path mutex):
//   - RX: the task reads bytes, assembles CR/LF lines, and pushes each line onto
//     the OTFrameMsg queue via dispatchOTGWInputLine (the seq5 enqueue helper).
//     The consumer (drainOTFrameQueue, loop() context) still parses via processOT.
//   - TX: handleCommandQueue()/checkCommandResponse()/cmdqueue[] stay loop-side;
//     sendPICSerial() and the ser2net net->serial relay no longer call
//     OTGWSerial.write() directly — they enqueue raw bytes onto otTxQueue, and
//     the task pops + writes them.
//
// TX message: a small POD chunk. Commands are <= MAX_BUFFER_WRITE; sendPICSerial
// appends CR/LF (+2). ser2net relays one byte at a time. 132 bytes covers both.
#define OT_TX_CHUNK_MAX (MAX_BUFFER_WRITE + 4)
struct OTTxMsg {
  uint8_t  bytes[OT_TX_CHUNK_MAX];  // raw bytes to write verbatim to the PIC UART
  uint16_t len;                     // payload length (1..OT_TX_CHUNK_MAX)
};
static_assert(std::is_trivially_copyable<OTTxMsg>::value,
              "OTTxMsg must be trivially copyable for value-copy FreeRTOS queue");

// Depth: command retries fire ~1/s and ser2net is interactive, so the TX queue
// is effectively drained every task tick (2 ms). 32 leaves slack for a ser2net
// command burst relayed byte-by-byte without ever filling.
#define OT_TX_QUEUE_DEPTH 32
extern PlatformQueue otTxQueue;   // raw-byte producer(loop)->consumer(task) TX queue

// enqueuePICTx — producer-side helper. Copies up to OT_TX_CHUNK_MAX bytes and
// sends by value to the PIC task. Returns false on a full queue (diagnostic
// drop). The ONLY runtime writers to the PIC UART are the task popping this
// queue; callers never touch OTGWSerial.write() themselves.
bool enqueuePICTx(const uint8_t *buf, size_t len);

// ===== TASK-1111: byte-transparent PIC passthrough to port 25238 ==========
//
// The ser2net mirror used to be line-based: the loop-side frame consumer wrote
// each assembled line followed by a synthesised CRLF. A payload that carries no
// line terminator therefore never reached an OTmonitor client (the diagnose PIC
// firmware declares its prompt as da "Enter test number: \032", where \032 is an
// end-of-string sentinel that is never transmitted, so the prompt genuinely has
// no newline), and a CR/LF/NUL inside a payload was eaten as a terminator.
//
// The passthrough is now a raw byte stream. It cannot be written from the PIC
// task (ADR-123 byte-I/O-only mandate: no network I/O in task context), so it
// crosses the task/loop seam through its own value queue, exactly like the
// frame path: picSerialDrainOnce() copies every byte it reads into a chunk and
// enqueues it, drainOTRawQueue() writes the chunks verbatim to OTGWstream. Line
// assembly still runs in the task, but only to feed the OT parser — it no
// longer gates what the network client receives.
#define OT_RAW_CHUNK_MAX 64
struct OTRawMsg {
  uint8_t bytes[OT_RAW_CHUNK_MAX];  // raw PIC bytes, forwarded verbatim
  uint8_t len;                      // payload length (1..OT_RAW_CHUNK_MAX)
};
static_assert(std::is_trivially_copyable<OTRawMsg>::value,
              "OTRawMsg must be trivially copyable for value-copy FreeRTOS queue");

// Depth 16 of 65-byte items (~1 KB SRAM). How much slack that buys depends on
// how full the chunks are, so the producer coalesces on a time window instead
// of on "the RX FIFO is momentarily empty": the task ticks every 2 ms and the
// PIC runs at 9600 baud (~1.04 ms/byte), so an end-of-burst flush would emit
// 1-2 byte chunks — one queue slot and one TCP segment per two bytes, and only
// ~32 bytes of total buffering. With the window, one OT line (~11 bytes) or one
// window's worth of a sustained stream (~29 bytes) travels as a single chunk:
// ~16 bursts of normal traffic, or ~0.5 s of continuous 9600-baud wire time,
// before the queue can fill. The added latency is invisible next to a prompt
// that is currently stranded forever.
#define OT_RAW_QUEUE_DEPTH 16
#define OT_RAW_COALESCE_MS 30
extern PlatformQueue otRawQueue;  // raw-byte producer(task)->consumer(loop) queue

// drainOTRawQueue — consumer-side. Pops every pending chunk and writes it
// verbatim to OTGWstream (port 25238). Runs in loop() context, called from
// drainOTFrameQueue(); no CR/LF is ever synthesised on this path.
void drainOTRawQueue();

// setupPICQueues: create otTxQueue and otRawQueue once the hardware mode is known; no-op in OT-Direct mode.
// Without them enqueuePICTx() returns false and drainOTRawQueue() does nothing.
void setupPICQueues();

// startPICSerialTask — create the dedicated PIC-UART task exactly once (ADR-044),
// called once from setup(). No-op in OT-Direct mode and on builds without a PIC (HAS_PIC==0): the
// function and its single call site exist so the abstraction is unconditional,
// but the body creates nothing.
void startPICSerialTask();

// picSerialTaskShouldPark — true when the task must release the UART to the
// loop-side code: during an OTDirect boot (combo: UART closed, OTDirect owns the
// OT path) or during a PIC/ESP flash (the loop-side flash FSM drives the UART
// and the OTGWSerial upgrade callbacks). Gated on isOTDirectEnabled() (NOT
// isPICEnabled()) so banner recovery after a boot-miss still runs the reader
// while state.pic.bAvailable is briefly false.
bool picSerialTaskShouldPark();

// waitForPICTaskParked — loop-side handshake. Spins (bounded, watchdog-fed)
// until the PIC task has acknowledged it is parked, so the flash FSM never
// drives the UART while the task is mid-read. Safe no-op if the task was never
// created (OTDirect boot / no PIC).
void waitForPICTaskParked();

// RAII guard for the MQTT publish gate. Saves/restores mqttPublishAllowed on scope exit
// so nested or interrupted gate operations can never leave the gate stuck false.
// Usage:  { OTPublishGate gate(shouldPublishMQTTForID(...)); decodeAndPublishOTValue(); }
struct OTPublishGate {
  bool _saved;
  explicit OTPublishGate(bool allow) : _saved(mqttPublishAllowed) { mqttPublishAllowed = allow; }
  ~OTPublishGate() { mqttPublishAllowed = _saved; }
  OTPublishGate(const OTPublishGate&) = delete;
  OTPublishGate& operator=(const OTPublishGate&) = delete;
};

// TASK-1576: the PIC takes at most 15 characters per command line. otgw-6.6 gateway.asm: rxbuffer res 16; SerialReceive
// stops advancing rxpointer at 15 (addlw 1 / skpdc) and writes 0 over the CR, so a 16th character silently replaces
// the 15th. The queue holds exactly that: 15 characters + NUL, and refuses anything longer instead of truncating.
#define PIC_CMD_MAX_LEN 15
struct OT_cmd_t { // see all possible commands for PIC here: https://otgw.tclcode.com/firmware.html
	char cmd[PIC_CMD_MAX_LEN + 1];
	int cmdlen;
	int retrycnt;
	unsigned long due;
};

#define CMDQUEUE_MAX 20
extern struct OT_cmd_t cmdqueue[CMDQUEUE_MAX];
extern int cmdQueueSize;  // fill-pointer: number of active entries (0..CMDQUEUE_MAX)
void pmChainStart();   // SAT: PM=3/15/48, one at a time on a PIC (TASK-1315)
void pmChainOnBoilerResponse(uint8_t id);
void pmChainTick();
bool pmChainBusy();       // SAT: a PM= is pending or queued (another one would replace it on a PIC); PM=25 is no obstacle (TASK-1371)
bool picPrioSlotBusy();   // SAT: the PIC priority slot waits for a boiler answer, or a PM=/TP= is queued (TASK-1653)
bool picBoardTretValid(); // SAT: a valid PR=E reading of the board return sensor ('R') in the last 5 minutes (TASK-1371, entry 135)
bool picBoardTretAbsent(); // SAT: it is settled in this boot that no board return sensor gives a reading (TASK-1371)
bool boilerMsgId28UnknownConfirmed(); // SAT: a boiler frame in THIS boot said Unknown-DataID for MsgID 28 (not only restored from file)

/**
 * Structure to hold Opentherm data packet content.
 * Use f88(), u16() or s16() functions to get appropriate value of data packet accoridng to id of message.
 */
/**
 * Structure to hold Opentherm data packet content.
 * Use f88(), u16() or s16() functions to get appropriate value of data packet according to id of message.
 */

enum OTGW_response_type {
	OTGW_BOILER,
	OTGW_THERMOSTAT,
	OTGW_ANSWER_THERMOSTAT,
	OTGW_REQUEST_BOILER,
	OTGW_PARITY_ERROR,
	OTGW_UNDEF	
};
#define OT_MSGTYPE_REQUEST  0  // masterslave: 0=master (thermostat → boiler request)
#define OT_MSGTYPE_RESPONSE 1  // masterslave: 1=slave  (boiler → thermostat response)

struct OpenthermData_t {
  char buf[10];
  byte len;
  uint32_t value;
  byte masterslave; //0=master, 1=slave
  byte type;
  byte id;
  byte valueHB;
  byte valueLB;
  byte rsptype;
  byte skipthis;   //when true, then do not send to MQTT (parity errors only — see ADR-096)
  byte bGatewaySubstituted; //ADR-096: true on the older frame in a (T,R) or (B,A) sequence
                            //  - on T: gateway sent R instead → suppresses canonical and /boiler for this T (R wins them)
                            //  - on B: gateway sent A instead → suppresses /thermostat for this B (A wins it)
                            //Worldview routing decisions consult this flag; see publishToSourceTopic() and
                            //is_value_valid_for_master_topic() in OTGW-Core.ino.
  byte bAnswerOverride;     //ADR-103: 1 only on an answer-override A (a (B,A) pair was detected); 0 (default)
                            //on a proxy A (no preceding B — e.g. MaxTSet/57). Proxy A reaches _thermostat,
                            //_boiler and canonical; answer-override A reaches _thermostat only (ADR-096 invariant).
  byte bLocalAnswer;        //TASK-1086: 1 on a frame the gateway made itself (OTDirect: every A, and every B in
                            //loopback mode), 0 on a frame from the bus. Such a frame is no boiler evidence: it
                            //neither sets nor retracts a boiler-unsupported verdict and marks no msgid
                            //acknowledged (TASK-1185). Rides the 1-frame delay with the frame, like bAnswerOverride.
  byte bReplayed;           //TASK-1185: 1 on a line the /otgw_simulation.log replay injected. Decoded and published
                            //like a bus frame, but no boiler evidence either: no verdict, no acknowledged bit, no
                            //SAT simulation hook. Rides the 1-frame delay with the frame.
  byte overrideMark;        //TASK-3981: OT_MARK_* (OToverrideMark.h): not 0 on a frame that holds a value the gateway put in.
                            //For the OT log and the list of overrides; it decides nothing for the main values or SAT.
  time_t time;
  char logts[16];   //"HH:MM:SS.mmmmmm" taken when the frame arrived
  /**
   * @return float representation of data packet value
   */
  float f88();

  /**
   * @param float number to set as value of this data packet
   */
  void f88(float value);

  /**
   * @return unsigned 16b integer representation of data packet value
   */
  uint16_t u16();

  /**
   * @param unsigned 16b integer number to set as value of this data packet
   */
  void u16(uint16_t value);

  /**
   * @return signed 16b integer representation of data packet value
   */
  int16_t s16();

  /**
   * @param signed 16b integer number to set as value of this data packet
   */
  void s16(int16_t value);
};

// External declarations for global variables
extern OpenthermData_t OTdata;
extern OpenthermData_t delayedOTdata;
extern OpenthermData_t tmpOTdata;

// ADR-118: gateway-override visibility store.
// The boiler-side-worldview gate (ADR-096/103, is_value_valid_for_master_topic)
// deliberately drops gateway-injected override values from canonical state, which
// makes a user's own override invisible. This small fixed-size store records the
// dropped value additively (canonical behaviour is unchanged) so it can be surfaced
// on WebUI / REST / MQTT. Platform-neutral; no #ifdef needed.
#define OVERRIDE_STORE_MAX        11        // 9 numeric override-capable ids + headroom
#define OVERRIDE_ACTIVE_TIMEOUT   600000UL  // ~10 min: an entry not refreshed within this window is stale

// kind discriminator: what the captured value means on each surface.
// In both cases the value that the gateway put in, never the one it replaced (ADR-438).
//  - ANSWER  : a Read-Ack of the gateway to the thermostat (A frame), e.g. Toutside after OT=.
//  - SUBSTITUTED : the write that the gateway sends to the boiler in the place of the one of
//              the thermostat (R frame), e.g. TSet after CS=, MaxTSet after SH=.
enum OTOverrideKind : uint8_t {
  OT_OVERRIDE_ANSWER       = 0,
  OT_OVERRIDE_SUBSTITUTED  = 1
};

struct OTOverrideEntry_t {
  uint8_t  id;        // OpenTherm message id
  uint8_t  kind;      // OTOverrideKind
  uint8_t  published; // TASK-1985: its retained <label>/override topic was published (cleared once when the entry goes stale)
  float    value;     // captured override value
  uint32_t lastSeen;  // millis() of last capture; active = (millis()-lastSeen) < OVERRIDE_ACTIVE_TIMEOUT
};

extern OTOverrideEntry_t otOverrideStore[OVERRIDE_STORE_MAX];

// Capture hook: record (find-or-allocate) an override value for msg id. Pure RAM write.
void recordOTOverride(uint8_t id, uint8_t kind, float value);
// Periodic publisher: emit retained <label>/override per active entry (MQTT path only).
void publishActiveOverrides();
// TASK-1991: after an MQTT connect, clear <label>/override topics retained from before a reboot (paced by the caller).
void startStaleOverrideClear();
bool staleOverrideClearStep();

#endif


/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
* 
***************************************************************************/
