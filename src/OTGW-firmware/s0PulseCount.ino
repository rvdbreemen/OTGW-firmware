/* 
 ***************************************************************************  
 **  Program  : s0PulseCount
 **  Version  : v2.0.0-beta.1053
 **
 **  Copyright (c) 2021-2024 Rob Roos / Robert van Breemen
 **     based on Framework ESP8266 from Willem Aandewiel
 **
 **  TERMS OF USE: MIT License. See bottom of file.                                                            
 ***************************************************************************      
 Functionality to measure number of pulses from a S0 output, eg from an energy consumption meter.
 The S0 port is to be connected in a NO mode, with pulse closing contact pulling a configurable pin to Low.
 MQ interface is enabled with Home Assistant AutoConfigure, using a virtual dataid (245).
 Settings are in settings.s0.* (see OTGW-firmware.h).
 */
 #include <Arduino.h>
 // forward declaration — s0sendMQ is defined later in this file
 void s0sendMQ();
 //-----------------------------------------------------------------------------------------------------------
 volatile uint16_t pulseCount = 0;                 // Number of pulses, used to measure energy.
 volatile uint32_t last_pulse_duration = 0;     // Duration of the time between last pulses

 //-----------------------------------------------------------------------------------------------------------
 void IRAM_ATTR IRQcounter() {
  static uint32_t last_interrupt_time = 0;
  volatile uint32_t interrupt_time;

 interrupt_time = millis() ;
  // If interrupts come faster than debouncetime, assume it's a bounce and ignore
  if (interrupt_time - last_interrupt_time > (volatile uint16_t)settings.s0.iDebounceTime)
  {
    pulseCount = pulseCount + 1;
    last_pulse_duration = interrupt_time - last_interrupt_time ;
  }
  last_interrupt_time = interrupt_time;
 }


 void initS0Count()
 {
   if (!settings.s0.bEnabled) return;
   if (settings.s0.iPin < 0) {                        // TASK-3120: not set (the user cleared it)
     DebugTln(F("S0 counter: no pin set, choose a pin in the settings; S0 not started"));
     return;
   }
   if (isBoardReservedPin(settings.s0.iPin)) {        // TASK-1552: never reconfigure a board pin
     DebugTf(PSTR("S0 counter: GPIO%d is used by the board, choose another pin; S0 not started\r\n"), settings.s0.iPin);
     return;
   }
   if (settings.sensors.bEnabled && settings.sensors.iPin == settings.s0.iPin) {   // TASK-3120: one pin cannot be a 1-wire bus and a pulse input
     DebugTf(PSTR("S0 counter: GPIO%d is used by the 1-wire sensors, choose another pin; S0 not started\r\n"), settings.s0.iPin);
     return;
   }
   //------------------------------------------------------------------------------------------------------------------------------

   pinMode(settings.s0.iPin, INPUT_PULLUP);         // Set interrupt pulse counting pin as input (Dig 3 / INT1)
   OTGWs0pulseCount=0;                                 // Make sure pulse count starts at zero
   attachInterrupt(digitalPinToInterrupt(settings.s0.iPin), IRQcounter, FALLING) ;
   DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("*** S0PulseCounter initialized on GPIO[%d] )\r\n"), settings.s0.iPin) ;
 } //end SETUP

 void sendS0Counters() 
 {
   time_t now = time(nullptr);
   if (!settings.s0.bEnabled) return;

   noInterrupts();
   uint16_t localPulseCount = pulseCount;
   uint32_t localPulseDuration = last_pulse_duration;
   if (localPulseCount != 0) {
     OTGWs0pulseCount = localPulseCount; 
     OTGWs0pulseCountTot = OTGWs0pulseCountTot + localPulseCount; 
     pulseCount = 0; 
   }
   interrupts();

   if (localPulseCount != 0) {
     OTGWs0powerkw = (float)3600000 / (float)settings.s0.iPulsekw / (float)localPulseDuration;
     DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("*** S0PulseCount(%d) S0PulseCountTot(%d)\r\n"), OTGWs0pulseCount, OTGWs0pulseCountTot) ;
     DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("*** S0LastPulsetime(%d) S0Pulsekw:(%4.3f) \r\n"), last_pulse_duration, OTGWs0powerkw) ;
     OTGWs0lasttime = now ;
#if HAS_REMOTE_TELEMETRY
     remoteTelemetryEvS0(localPulseCount, OTGWs0pulseCountTot, localPulseDuration);   // TASK-1473
#endif
     if (settings.mqtt.bEnable ) {
       s0sendMQ() ; 
     }  
   }
 } 

 void s0sendMQ() 
 {
 //Build string for MQTT
 char _msg[15]{0};
 otTopic[0] = '\0';
 snprintf_P(otTopic, sizeof(otTopic), PSTR("s0pulsecount"));
 snprintf_P(_msg, sizeof _msg, PSTR("%d"), OTGWs0pulseCount);
 sendMQTTData(otTopic, _msg);

 snprintf_P(otTopic, sizeof(otTopic), PSTR("s0pulsecounttot"));
 snprintf_P(_msg, sizeof _msg, PSTR("%d"), OTGWs0pulseCountTot);
 sendMQTTData(otTopic, _msg);

 snprintf_P(otTopic, sizeof(otTopic), PSTR("s0pulsetime"));
 snprintf_P(_msg, sizeof _msg, PSTR("%d"), last_pulse_duration);
 sendMQTTData(otTopic, _msg);

 snprintf_P(otTopic, sizeof(otTopic), PSTR("s0powerkw"));
 snprintf_P(_msg, sizeof _msg, PSTR("%4.3f"), OTGWs0powerkw);
 sendMQTTData(otTopic, _msg);

 }


 /***************************************************************************
 *
 * Permission is hereby granted, free of charge, to any person obtaining a
 * copy of this software and associated documentation files (the
 * "Software"), to deal in the Software without restriction, including
 * without limitation the rights to use, copy, modify, merge, publish,
 * distribute, sublicense, and/or sell copies of the Software, and to permit
 * persons to whom the Software is furnished to do so, subject to the
 * following conditions:
 *
 * The above copyright notice and this permission notice shall be included
 * in all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
 * OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
 * MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
 * IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
 * CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT
 * OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR
 * THE USE OR OTHER DEALINGS IN THE SOFTWARE.
 * 
 ****************************************************************************
 */
