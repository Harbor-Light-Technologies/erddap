"""GENERATED FILE - do not edit.  Made by scripts/java_to_python.py.

A statement-for-statement Python translation of three methods of ERDDAP:
EDDTable.writeFGDC, the ISO 19115-2 branch of EDDTable.writeISO19115, and
Erddap.theSchemaDotOrgDatasetJson (the .croissant response).
ERDDAP is Copyright NOAA and its contributors, licensed under the Apache License 2.0.
"""
# ruff: noqa
# fmt: off
from .metadata_shims import *


def writeFGDC(self, language, writer):
    if ((self.lonIndex < 0) or (self.latIndex < 0)):
        raise J.error(J.new_SimpleException(EDStatic.bilingual(language, J.add(EDStatic.messages.get(Message.QUERY_ERROR, 0), EDStatic.messages.get(Message.NO_XXX_NO_LL, 0)), J.add(EDStatic.messages.get(Message.QUERY_ERROR, language), EDStatic.messages.get(Message.NO_XXX_NO_LL, language)))))
    tErddapUrl = EDStatic.preferredErddapUrl
    datasetUrl = J.add(J.add(J.add(J.add(tErddapUrl, '/'), self.dapProtocol), '/'), self.datasetID())
    sosUrl = J.add(J.add(J.add(J.add(tErddapUrl, '/sos/'), self.datasetID()), '/'), self.sosServer)
    wmsUrl = J.add(J.add(J.add(J.add(tErddapUrl, '/wms/'), self.datasetID()), '/'), self.WMS_SERVER)
    domain = EDStatic.config.baseUrl
    if J.call(domain, 'startsWith', 'http://'):
        domain = J.call(domain, 'substring', 7)
    elif J.call(domain, 'startsWith', 'https://'):
        domain = J.call(domain, 'substring', 8)
    eddCreationDate = String2.replaceAll(Calendar2.millisToIsoDateString(self.creationTimeMillis()), '-', '')
    unknown = 'Unknown'
    acknowledgement = J.call(self.combinedGlobalAttributes, 'getString', language, 'acknowledgement')
    if (acknowledgement is None):
        acknowledgement = J.call(self.combinedGlobalAttributes, 'getString', language, 'acknowledgment')
    cdmDataType = J.call(self.combinedGlobalAttributes, 'getString', language, 'cdm_data_type')
    contributorName = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_name')
    contributorEmail = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_email')
    contributorRole = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_role')
    creatorName = J.call(self.combinedGlobalAttributes, 'getString', language, 'creator_name')
    creatorEmail = J.call(self.combinedGlobalAttributes, 'getString', language, 'creator_email')
    dateCreated = Calendar2.tryToIsoString(J.call(self.combinedGlobalAttributes, 'getString', language, 'date_created'))
    dateIssued = Calendar2.tryToIsoString(J.call(self.combinedGlobalAttributes, 'getString', language, 'date_issued'))
    if (J.call(dateCreated, 'length') > 10):
        dateCreated = J.call(dateCreated, 'substring', 0, 10)
    if (J.call(dateIssued, 'length') > 10):
        dateIssued = J.call(dateIssued, 'substring', 0, 10)
    if J.call(dateCreated, 'startsWith', '0000'):
        dateCreated = ''
    if J.call(dateIssued, 'startsWith', '0000'):
        dateIssued = ''
    dateCreated = String2.replaceAll(dateCreated, '-', '')
    dateIssued = String2.replaceAll(dateIssued, '-', '')
    history = J.call(self.combinedGlobalAttributes, 'getString', language, 'history')
    infoUrl = J.call(self.combinedGlobalAttributes, 'getString', language, 'infoUrl')
    institution = J.call(self.combinedGlobalAttributes, 'getString', language, 'institution')
    keywords = J.call(self.combinedGlobalAttributes, 'getString', language, 'keywords')
    keywordsVocabulary = J.call(self.combinedGlobalAttributes, 'getString', language, 'keywords_vocabulary')
    if (keywords is None):
        keywords = EDStatic.config.keywords
        keywordsVocabulary = None
    license = J.call(self.combinedGlobalAttributes, 'getString', language, 'license')
    project = J.call(self.combinedGlobalAttributes, 'getString', language, 'project')
    if (project is None):
        project = institution
    references = J.call(self.combinedGlobalAttributes, 'getString', language, 'references')
    satellite = J.call(self.combinedGlobalAttributes, 'getString', language, 'satellite')
    sensor = J.call(self.combinedGlobalAttributes, 'getString', language, 'sensor')
    sourceUrl = self.publicSourceUrl(language)
    standardNameVocabulary = J.call(self.combinedGlobalAttributes, 'getString', language, 'standard_name_vocabulary')
    adminInstitution = (unknown if (EDStatic.config.adminInstitution is None) else EDStatic.config.adminInstitution)
    adminIndividualName = (unknown if (EDStatic.config.adminIndividualName is None) else EDStatic.config.adminIndividualName)
    adminPosition = (unknown if (EDStatic.config.adminPosition is None) else EDStatic.config.adminPosition)
    adminPhone = (unknown if (EDStatic.config.adminPhone is None) else EDStatic.config.adminPhone)
    adminAddress = (unknown if (EDStatic.config.adminAddress is None) else EDStatic.config.adminAddress)
    adminCity = (unknown if (EDStatic.config.adminCity is None) else EDStatic.config.adminCity)
    adminStateOrProvince = (unknown if (EDStatic.config.adminStateOrProvince is None) else EDStatic.config.adminStateOrProvince)
    adminPostalCode = (unknown if (EDStatic.config.adminPostalCode is None) else EDStatic.config.adminPostalCode)
    adminCountry = (unknown if (EDStatic.config.adminCountry is None) else EDStatic.config.adminCountry)
    adminEmail = (unknown if (EDStatic.config.adminEmail is None) else EDStatic.config.adminEmail)
    testMinimalMetadata = False
    if ((acknowledgement is None) or testMinimalMetadata):
        acknowledgement = unknown
    if ((cdmDataType is None) or testMinimalMetadata):
        cdmDataType = self.CDM_OTHER
    if ((contributorName is None) or testMinimalMetadata):
        contributorName = unknown
    if ((contributorEmail is None) or testMinimalMetadata):
        contributorEmail = unknown
    if ((contributorRole is None) or testMinimalMetadata):
        contributorRole = unknown
    if ((creatorName is None) or testMinimalMetadata):
        creatorName = unknown
    if ((creatorEmail is None) or testMinimalMetadata):
        creatorEmail = unknown
    if ((dateCreated is None) or testMinimalMetadata):
        dateCreated = unknown
    if ((dateIssued is None) or testMinimalMetadata):
        dateIssued = unknown
    if ((history is None) or testMinimalMetadata):
        history = unknown
    if ((infoUrl is None) or testMinimalMetadata):
        infoUrl = unknown
    if ((institution is None) or testMinimalMetadata):
        institution = unknown
    if ((keywords is None) or testMinimalMetadata):
        keywords = unknown
    if ((keywordsVocabulary is None) or testMinimalMetadata):
        keywordsVocabulary = unknown
    if ((license is None) or testMinimalMetadata):
        license = unknown
    if ((project is None) or testMinimalMetadata):
        project = unknown
    if ((references is None) or testMinimalMetadata):
        references = unknown
    if ((satellite is None) or testMinimalMetadata):
        satellite = unknown
    if ((sensor is None) or testMinimalMetadata):
        sensor = unknown
    if ((sourceUrl is None) or testMinimalMetadata):
        sourceUrl = unknown
    if ((standardNameVocabulary is None) or testMinimalMetadata):
        standardNameVocabulary = unknown
    latEdv = self.dataVariables[self.latIndex]
    lonEdv = self.dataVariables[self.lonIndex]
    timeEdv = (None if (((self.timeIndex < 0) or testMinimalMetadata)) else self.dataVariables[self.timeIndex])
    minTime = ''
    maxTime = ''
    if (timeEdv is not None):
        minTime = J.call(timeEdv, 'destinationMinString')
        maxTime = J.call(timeEdv, 'destinationMaxString')
        if (J.call(minTime, 'length') > 10):
            minTime = J.call(minTime, 'substring', 0, 10)
        if (J.call(maxTime, 'length') > 10):
            maxTime = J.call(maxTime, 'substring', 0, 10)
        if J.call(minTime, 'startsWith', '0000'):
            minTime = ''
        if J.call(maxTime, 'startsWith', '0000'):
            maxTime = ''
        minTime = String2.replaceAll(minTime, '-', '')
        maxTime = String2.replaceAll(maxTime, '-', '')
    standardNames = J.new_StringArray()
    if (not testMinimalMetadata):
        for dataVariable in self.dataVariables:
            sn = J.call(J.call(dataVariable, 'combinedAttributes'), 'getString', language, 'standard_name')
            if (sn is not None):
                J.call(standardNames, 'add', sn)
    adminCntinfo = J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('            <cntinfo>\n', '              <cntorgp>\n'), '                <cntorg>'), XML.encodeAsXML(adminInstitution)), '</cntorg>\n'), '                <cntper>'), XML.encodeAsXML(adminIndividualName)), '</cntper>\n'), '              </cntorgp>\n'), '              <cntpos>'), XML.encodeAsXML(adminPosition)), '</cntpos>\n'), '              <cntaddr>\n'), '                <addrtype>Mailing and Physical Address</addrtype>\n'), '                <address>'), XML.encodeAsXML(adminAddress)), '</address>\n'), '                <city>'), XML.encodeAsXML(adminCity)), '</city>\n'), '                <state>'), XML.encodeAsXML(adminStateOrProvince)), '</state>\n'), '                <postal>'), XML.encodeAsXML(adminPostalCode)), '</postal>\n'), '                <country>'), XML.encodeAsXML(adminCountry)), '</country>\n'), '              </cntaddr>\n'), '              <cntvoice>'), XML.encodeAsXML(adminPhone)), '</cntvoice>\n'), '              <cntemail>'), XML.encodeAsXML(adminEmail)), '</cntemail>\n'), '            </cntinfo>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('<?xml version="1.0" encoding="UTF-8"?>\n', '<metadata xmlns:xsi="https://www.w3.org/2001/XMLSchema-instance" '), 'xsi:noNamespaceSchemaLocation="http://fgdcxml.sourceforge.net/schema/fgdc-std-012-2002/fgdc-std-012-2002.xsd" '), '>\n'), '  <idinfo>\n'), '    <citation>\n'), '      <citeinfo>\n'), '        <origin>\n'), XML.encodeAsXML(J.add(J.add(J.add(J.add(J.add(J.add(J.add((('' if J.call(unknown, 'equals', project) else J.add(J.add('Project: ', project), '\n'))), (('' if J.call(unknown, 'equals', creatorName) else J.add(J.add('Name: ', creatorName), '\n')))), (('' if J.call(unknown, 'equals', creatorEmail) else J.add(J.add('Email: ', creatorEmail), '\n')))), 'Institution: '), institution), '\n'), (('' if J.call(unknown, 'equals', infoUrl) else J.add(J.add('InfoURL: ', infoUrl), '\n')))), (('' if J.call(unknown, 'equals', sourceUrl) else J.add(J.add('Source URL: ', sourceUrl), '\n')))))), '        </origin>\n'), '        <pubdate>'), XML.encodeAsXML((eddCreationDate if J.call(unknown, 'equals', dateIssued) else dateIssued))), '</pubdate>\n'), '        <title>'), XML.encodeAsXML(self.title(language))), '</title>\n'), '        <edition>'), unknown), '</edition>\n'), '        <geoform>tabular digital data</geoform>\n'), '        <pubinfo>\n'), '          <pubplace>'), XML.encodeAsXML(J.add(J.add(J.add(J.add(adminCity, ', '), adminStateOrProvince), ', '), adminCountry))), '</pubplace>\n'), '          <publish>'), XML.encodeAsXML(J.add(J.add(J.add('ERDDAP, version ', EDStatic.erddapVersion), ', at '), adminInstitution))), '</publish>\n'), '        </pubinfo>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add('        <onlink>', XML.encodeAsXML(J.add(datasetUrl, '.html'))), '</onlink>\n'), (('' if (J.call(self.accessibleViaMAG, 'length') > 0) else J.add(J.add('        <onlink>', XML.encodeAsXML(J.add(datasetUrl, '.graph'))), '</onlink>\n')))), (('' if (J.call(self.accessibleViaSubset, 'length') > 0) else J.add(J.add('        <onlink>', XML.encodeAsXML(J.add(datasetUrl, '.subset'))), '</onlink>\n')))), (('' if (J.call(self.accessibleViaSOS, 'length') > 0) else J.add(J.add('        <onlink>', XML.encodeAsXML(sosUrl)), '</onlink>\n')))), (('' if (J.call(self.accessibleViaWMS, 'length') > 0) else J.add(J.add('        <onlink>', XML.encodeAsXML(wmsUrl)), '</onlink>\n')))))
    if (not J.call(unknown, 'equals', project)):
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add('        <lworkcit>\n', '          <citeinfo>\n'), '            <origin>'), XML.encodeAsXML(project)), '</origin>\n'), '          </citeinfo>\n'), '        </lworkcit>\n'))
    J.call(writer, 'write', '      </citeinfo>\n    </citation>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('    <descript>\n', '      <abstract>'), XML.encodeAsXML(self.summary(language))), '</abstract>\n'), '      <purpose>'), unknown), '</purpose>\n'), '      <supplinf>'), XML.encodeAsXML(infoUrl)), '</supplinf>\n'), '    </descript>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('    <timeperd>\n', '      <timeinfo>\n'), '        <rngdates>\n'), '          <begdate>'), ((unknown if J.call(minTime, 'isEmpty') else minTime))), '</begdate>\n'), '          <enddate>'), ((unknown if J.call(maxTime, 'isEmpty') else maxTime))), '</enddate>\n'), '        </rngdates>\n'), '      </timeinfo>\n'), '      <current>ground condition</current>\n'), '    </timeperd>\n'))
    lonMin = J.cast_float(Math2.minMax((-180), 180, J.call(lonEdv, 'destinationMinDouble')))
    lonMax = J.cast_float(Math2.minMax((-180), 180, J.call(lonEdv, 'destinationMaxDouble')))
    if (((J.call(lonEdv, 'destinationMinDouble') >= 0) and (J.call(lonEdv, 'destinationMinDouble') <= 20)) and (J.call(lonEdv, 'destinationMaxDouble') >= 340)):
        lonMin = (-180)
        lonMax = 180
    elif (J.call(lonEdv, 'destinationMinDouble') >= 180):
        lonMin = J.cast_float(Math2.minMax((-180), 180, (J.call(lonEdv, 'destinationMinDouble') - 360)))
        lonMax = J.cast_float(Math2.minMax((-180), 180, (J.call(lonEdv, 'destinationMaxDouble') - 360)))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('    <status>\n', '      <progress>Complete</progress>\n'), '      <update>As needed</update>\n'), '    </status>\n'), '    <spdom>\n'), '      <bounding>\n'), '        <westbc>'), lonMin), '</westbc>\n'), '        <eastbc>'), lonMax), '</eastbc>\n'), '        <northbc>'), J.cast_float(Math2.minMax((-90), 90, J.call(latEdv, 'destinationMaxDouble')))), '</northbc>\n'), '        <southbc>'), J.cast_float(Math2.minMax((-90), 90, J.call(latEdv, 'destinationMinDouble')))), '</southbc>\n'), '      </bounding>\n'), '    </spdom>\n'))
    kar = StringArray.fromCSVNoBlanks(keywords)
    J.call(writer, 'write', J.add(J.add(J.add(J.add('    <keywords>\n', '      <theme>\n'), '        <themekt>'), (('Uncontrolled' if J.call(unknown, 'equals', keywordsVocabulary) else XML.encodeAsXML(keywordsVocabulary)))), '</themekt>\n'))
    i = 0
    while (i < J.call(kar, 'size')):
        try:
            J.call(writer, 'write', J.add(J.add('        <themekey>', XML.encodeAsXML(J.call(kar, 'get', i))), '</themekey>\n'))
        finally:
            i += 1
    J.call(writer, 'write', '      </theme>\n')
    if (J.call(standardNames, 'size') > 0):
        J.call(writer, 'write', J.add(J.add(J.add('      <theme>\n', '        <themekt>'), XML.encodeAsXML(('Uncontrolled' if J.call(unknown, 'equals', standardNameVocabulary) else standardNameVocabulary))), '</themekt>\n'))
        i = 0
        while (i < J.call(standardNames, 'size')):
            try:
                J.call(writer, 'write', J.add(J.add('        <themekey>', XML.encodeAsXML(J.call(standardNames, 'get', i))), '</themekey>\n'))
            finally:
                i += 1
        J.call(writer, 'write', '      </theme>\n')
    J.call(writer, 'write', '    </keywords>\n')
    if ((not J.call(unknown, 'equals', satellite)) or (not J.call(unknown, 'equals', sensor))):
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('    <plainsid>\n', '      <missname>'), XML.encodeAsXML(project)), '</missname>\n'), '      <platflnm>'), XML.encodeAsXML(satellite)), '</platflnm>\n'), '      <platfsnm>'), XML.encodeAsXML(satellite)), '</platfsnm>\n'), '      <instflnm>'), XML.encodeAsXML(sensor)), '</instflnm>\n'), '      <instshnm>'), XML.encodeAsXML(sensor)), '</instshnm>\n'), '    </plainsid>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add('    <accconst>', (('None.' if (self.getAccessibleTo() is None) else 'Authorized users only'))), '</accconst>\n'), '    <useconst>'), XML.encodeAsXML(license)), '</useconst>\n'))
    conOrg = institution
    conName = creatorName
    conEmail = creatorEmail
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('    <ptcontac>\n', '      <cntinfo>\n'), '        <cntorgp>\n'), '          <cntorg>'), XML.encodeAsXML(conOrg)), '</cntorg>\n'), '          <cntper>'), XML.encodeAsXML(conName)), '</cntper>\n'), '        </cntorgp>\n'), '        <cntpos>'), XML.encodeAsXML(unknown)), '</cntpos>\n'), '        <cntaddr>\n'), '          <addrtype>Mailing and Physical Address</addrtype>\n'), '          <address>'), unknown), '</address>\n'), '          <city>'), unknown), '</city>\n'), '          <state>'), unknown), '</state>\n'), '          <postal>'), unknown), '</postal>\n'), '          <country>'), unknown), '</country>\n'), '        </cntaddr>\n'), '        <cntvoice>'), XML.encodeAsXML(unknown)), '</cntvoice>\n'), '        <cntemail>'), XML.encodeAsXML(conEmail)), '</cntemail>\n'), '      </cntinfo>\n'), '    </ptcontac>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add('    <browse>\n', '      <browsen>'), XML.encodeAsXML(J.add(datasetUrl, '.graph'))), '</browsen>\n'), '      <browsed>Web page to make a customized map or graph of the data</browsed>\n'), '      <browset>HTML</browset>\n'), '    </browse>\n'))
    if ((((not J.call(unknown, 'equals', contributorName)) or (not J.call(unknown, 'equals', contributorEmail))) or (not J.call(unknown, 'equals', contributorRole))) or (not J.call(unknown, 'equals', acknowledgement))):
        J.call(writer, 'write', J.add(J.add('    <datacred>', XML.encodeAsXML(J.add(J.add(J.add((('' if J.call(unknown, 'equals', contributorName) else J.add(J.add('Contributor Name: ', contributorName), '\n'))), (('' if J.call(unknown, 'equals', contributorEmail) else J.add(J.add('Contributor Email: ', contributorEmail), '\n')))), (('' if J.call(unknown, 'equals', contributorRole) else J.add(J.add('Contributor Role: ', contributorRole), '\n')))), (('' if J.call(unknown, 'equals', acknowledgement) else J.add(J.add('Acknowledgement: ', acknowledgement), '\n')))))), '    </datacred>\n'))
    J.call(writer, 'write', '  </idinfo>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <dataqual>\n', '    <logic>'), unknown), '</logic>\n'), '    <complete>'), unknown), '</complete>\n'), '    <posacc>\n'), '      <horizpa>\n'), '        <horizpar>'), unknown), '</horizpar>\n'), '      </horizpa>\n'), '      <vertacc>\n'), '        <vertaccr>'), unknown), '</vertaccr>\n'), '      </vertacc>\n'), '    </posacc>\n'), '    <lineage>\n'))
    historyLines = String2.split(history, '\n')
    for step in historyLines:
        date = unknown
        spo = J.call(step, 'indexOf', ' ')
        if ((spo >= 10) and J.call(J.call(step, 'substring', 0, 10), 'matches', '[0-9]{4}-[0-9]{2}-[0-9]{2}')):
            date = String2.replaceAll(J.call(step, 'substring', 0, 10), '-', '')
        else:
            spo = 0
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <procstep>\n', '        <procdesc>'), XML.encodeAsXML(J.call(J.call(step, 'substring', spo), 'trim'))), '</procdesc>\n'), '        <procdate>'), XML.encodeAsXML(date)), '</procdate>\n'), '      </procstep>\n'))
    J.call(writer, 'write', '    </lineage>\n  </dataqual>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <spdoinfo>\n', '    <direct>Point</direct>\n'), '    <ptvctinf>\n'), '      <sdtstrm>\n'), '        <sdtstyp>'), XML.encodeAsXML(('Point' if J.call(cdmDataType, 'equals', self.CDM_PROFILE) else ('Node, network' if J.call(cdmDataType, 'equals', self.CDM_RADIALSWEEP) else ('Point' if J.call(cdmDataType, 'equals', self.CDM_TIMESERIES) else ('Point' if J.call(cdmDataType, 'equals', self.CDM_TIMESERIESPROFILE) else ('Node, network' if J.call(cdmDataType, 'equals', self.CDM_SWATH) else ('String' if J.call(cdmDataType, 'equals', self.CDM_TRAJECTORY) else ('String' if J.call(cdmDataType, 'equals', self.CDM_TRAJECTORYPROFILE) else 'Point'))))))))), '</sdtstyp>\n'), '      </sdtstrm>\n'), '    </ptvctinf>\n'), '  </spdoinfo>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <distinfo>\n', '    <distrib>\n'), adminCntinfo), '    </distrib>\n'), '    <resdesc>'), XML.encodeAsXML(J.add(J.add('ERDDAP, version ', EDStatic.erddapVersion), ': get metadata; download data; make graphs and maps.'))), '</resdesc>\n'), '    <distliab>'), XML.encodeAsXML(license)), '</distliab>\n'), '    <stdorder>\n'))
    dataFileTypes = EDD.getFileTypeOptions(False, FileCategory.DATA)
    ft = 0
    while (ft < J.call(dataFileTypes, 'size')):
        try:
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <digform>\n', '        <digtinfo>\n'), '          <formname>'), J.call(J.call(dataFileTypes, 'get', ft), 'getFileTypeName')), '</formname>\n'), '          <formvern>1</formvern>\n'), '          <formspec>'), XML.encodeAsXML(J.add(J.add(J.call(J.call(dataFileTypes, 'get', ft), 'getTableDescription', language), ' '), J.call(J.call(dataFileTypes, 'get', ft), 'getInfoUrl')))), '</formspec>\n'), '        </digtinfo>\n'), '        <digtopt>\n'), '          <onlinopt>\n'), '            <computer>\n'), '              <networka>\n'), '                <networkr>'), XML.encodeAsXML(J.add(datasetUrl, '.html'))), '</networkr>\n'), '              </networka>\n'), '            </computer>\n'), '          </onlinopt>\n'), '        </digtopt>\n'), '      </digform>\n'))
        finally:
            ft += 1
    imageFileTypes = EDD.getFileTypeOptions(False, FileCategory.IMAGE)
    ft = 0
    while (ft < J.call(imageFileTypes, 'size')):
        try:
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <digform>\n', '        <digtinfo>\n'), '          <formname>'), J.call(J.call(imageFileTypes, 'get', ft), 'getFileTypeName')), '</formname>\n'), '          <formvern>1</formvern>\n'), '          <formspec>'), XML.encodeAsXML(J.add(J.add(J.call(J.call(imageFileTypes, 'get', ft), 'getTableDescription', language), ' '), J.call(J.call(imageFileTypes, 'get', ft), 'getInfoUrl')))), '</formspec>\n'), '        </digtinfo>\n'), '        <digtopt>\n'), '          <onlinopt>\n'), '            <computer>\n'), '              <networka>\n'), '                <networkr>'), XML.encodeAsXML(J.add(datasetUrl, '.graph'))), '</networkr>\n'), '              </networka>\n'), '            </computer>\n'), '          </onlinopt>\n'), '        </digtopt>\n'), '      </digform>\n'))
        finally:
            ft += 1
    J.call(writer, 'write', '      <fees>None</fees>\n    </stdorder>\n  </distinfo>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <metainfo>\n', '    <metd>'), eddCreationDate), '</metd>\n'), '    <metc>\n'), adminCntinfo), '    </metc>\n'), '    <metstdn>Content Standard for Digital Geospatial Metadata</metstdn>\n'), '    <metstdv>FGDC-STD-012-2002</metstdv>\n'), '    <mettc>universal time</mettc>\n'), '    <metac>'), XML.encodeAsXML(('None.' if (self.getAccessibleTo() is None) else 'Authorized users only'))), '</metac>\n'), '    <metuc>'), XML.encodeAsXML(license)), '</metuc>\n'), '  </metainfo>\n'), '</metadata>\n'))


def writeISO19115_2(self, language, writer, version):
    if ((version == ISO_VERSION.ISO19115_3_2016) or (version == ISO_VERSION.ISO19139_2007)):
        self.lower_writeISO19115(language, writer, version)
        return
    if ((self.lonIndex < 0) or (self.latIndex < 0)):
        raise J.error(J.new_SimpleException(EDStatic.bilingual(language, J.add(EDStatic.messages.get(Message.QUERY_ERROR, 0), EDStatic.messages.get(Message.NO_XXX_NO_LL, 0)), J.add(EDStatic.messages.get(Message.QUERY_ERROR, language), EDStatic.messages.get(Message.NO_XXX_NO_LL, language)))))
    tErddapUrl = EDStatic.preferredErddapUrl
    datasetUrl = J.add(J.add(tErddapUrl, '/tabledap/'), self.datasetID)
    wmsUrl = J.add(J.add(J.add(J.add(tErddapUrl, '/wms/'), self.datasetID()), '/'), self.WMS_SERVER)
    domain = EDStatic.config.baseUrl
    if J.call(domain, 'startsWith', 'http://'):
        domain = J.call(domain, 'substring', 7)
    elif J.call(domain, 'startsWith', 'https://'):
        domain = J.call(domain, 'substring', 8)
    eddCreationDate = Calendar2.millisToIsoDateString(self.creationTimeMillis())
    acknowledgement = J.call(self.combinedGlobalAttributes, 'getString', language, 'acknowledgement')
    if (acknowledgement is None):
        acknowledgement = J.call(self.combinedGlobalAttributes, 'getString', language, 'acknowledgment')
    contributorName = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_name')
    contributorEmail = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_email')
    contributorRole = J.call(self.combinedGlobalAttributes, 'getString', language, 'contributor_role')
    creatorName = J.call(self.combinedGlobalAttributes, 'getString', language, 'creator_name')
    creatorEmail = J.call(self.combinedGlobalAttributes, 'getString', language, 'creator_email')
    creatorType = J.call(self.combinedGlobalAttributes, 'getString', language, 'creator_type')
    creatorType = String2.validateAcddContactType(creatorType)
    if ((not String2.isSomething2(creatorType)) and String2.isSomething2(creatorName)):
        creatorType = String2.guessAcddContactType(creatorName)
    if (creatorType is None):
        creatorType = 'person'
    dateCreated = Calendar2.tryToIsoString(J.call(self.combinedGlobalAttributes, 'getString', language, 'date_created'))
    dateIssued = Calendar2.tryToIsoString(J.call(self.combinedGlobalAttributes, 'getString', language, 'date_issued'))
    if (J.call(dateCreated, 'length') > 10):
        dateCreated = J.call(dateCreated, 'substring', 0, 10)
    if (J.call(dateIssued, 'length') > 10):
        dateIssued = J.call(dateIssued, 'substring', 0, 10)
    if J.call(dateCreated, 'startsWith', '0000'):
        dateCreated = ''
    if J.call(dateIssued, 'startsWith', '0000'):
        dateIssued = ''
    history = J.call(self.combinedGlobalAttributes, 'getString', language, 'history')
    infoUrl = J.call(self.combinedGlobalAttributes, 'getString', language, 'infoUrl')
    institution = J.call(self.combinedGlobalAttributes, 'getString', language, 'institution')
    keywords = J.call(self.combinedGlobalAttributes, 'getString', language, 'keywords')
    if (keywords is None):
        keywords = EDStatic.config.keywords
    license = J.call(self.combinedGlobalAttributes, 'getString', language, 'license')
    project = J.call(self.combinedGlobalAttributes, 'getString', language, 'project')
    if (project is None):
        project = institution
    standardNameVocabulary = J.call(self.combinedGlobalAttributes, 'getString', language, 'standard_name_vocabulary')
    testMinimalMetadata = False
    if testMinimalMetadata:
        acknowledgement = None
        contributorName = None
        contributorEmail = None
        contributorRole = None
        creatorName = None
        creatorEmail = None
        dateCreated = None
        dateIssued = None
        history = None
        keywords = None
        license = None
        project = None
        standardNameVocabulary = None
    if (not String2.isSomething(dateCreated)):
        dateCreated = (dateIssued if String2.isSomething(dateIssued) else eddCreationDate)
    latEdv = self.dataVariables[self.latIndex]
    lonEdv = self.dataVariables[self.lonIndex]
    timeEdv = (None if ((self.timeIndex < 0) or testMinimalMetadata) else self.dataVariables[self.timeIndex])
    altEdv = (None if ((self.altIndex < 0) or testMinimalMetadata) else self.dataVariables[self.altIndex])
    depthEdv = (None if ((self.depthIndex < 0) or testMinimalMetadata) else self.dataVariables[self.depthIndex])
    minTime = ''
    maxTime = ''
    if (timeEdv is not None):
        minTime = J.call(timeEdv, 'destinationMinString')
        maxTime = J.call(timeEdv, 'destinationMaxString')
        if J.call(minTime, 'startsWith', '0000'):
            minTime = ''
        if J.call(maxTime, 'startsWith', '0000'):
            maxTime = ''
    minVert = Double.NaN
    maxVert = Double.NaN
    if (altEdv is not None):
        minVert = J.call(altEdv, 'destinationMinDouble')
        maxVert = J.call(altEdv, 'destinationMaxDouble')
    elif (depthEdv is not None):
        minVert = (-J.call(depthEdv, 'destinationMaxDouble'))
        maxVert = (-J.call(depthEdv, 'destinationMinDouble'))
    standardNames = J.new_StringArray()
    if (not testMinimalMetadata):
        for dataVariable in self.dataVariables:
            sn = J.call(J.call(dataVariable, 'combinedAttributes'), 'getString', language, 'standard_name')
            if (sn is not None):
                J.call(standardNames, 'add', sn)
    lonMin = J.cast_float(J.call(lonEdv, 'destinationMinDouble'))
    lonMax = J.cast_float(J.call(lonEdv, 'destinationMaxDouble'))
    if ((not Float.isNaN(lonMin)) and (not Float.isNaN(lonMax))):
        lonMin = J.cast_float(Math2.minMax((-180), 180, lonMin))
        lonMax = J.cast_float(Math2.minMax((-180), 180, lonMax))
        if (((J.call(lonEdv, 'destinationMinDouble') >= 0) and (J.call(lonEdv, 'destinationMinDouble') <= 20)) and (J.call(lonEdv, 'destinationMaxDouble') >= 340)):
            lonMin = (-180)
            lonMax = 180
        elif (J.call(lonEdv, 'destinationMinDouble') >= 180):
            lonMin = J.cast_float(Math2.minMax((-180), 180, (J.call(lonEdv, 'destinationMinDouble') - 360)))
            lonMax = J.cast_float(Math2.minMax((-180), 180, (J.call(lonEdv, 'destinationMaxDouble') - 360)))
    latMin = J.cast_float(J.call(latEdv, 'destinationMinDouble'))
    latMax = J.cast_float(J.call(latEdv, 'destinationMaxDouble'))
    if (not Float.isNaN(latMin)):
        latMin = J.cast_float(Math2.minMax((-90), 90, latMin))
    if (not Float.isNaN(latMax)):
        latMax = J.cast_float(Math2.minMax((-90), 90, latMax))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('<?xml version="1.0" encoding="UTF-8"?>\n', '<gmi:MI_Metadata  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"\n'), '  xsi:schemaLocation="https://www.isotc211.org/2005/gmi https://data.noaa.gov/resources/iso19139/schema.xsd"\n'), '  xmlns:xlink="http://www.w3.org/1999/xlink"\n'), '  xmlns:gco="http://www.isotc211.org/2005/gco"\n'), '  xmlns:gmd="http://www.isotc211.org/2005/gmd"\n'), '  xmlns:gmx="http://www.isotc211.org/2005/gmx"\n'), '  xmlns:gml="http://www.opengis.net/gml/3.2"\n'), '  xmlns:gss="http://www.isotc211.org/2005/gss"\n'), '  xmlns:gts="http://www.isotc211.org/2005/gts"\n'), '  xmlns:gsr="http://www.isotc211.org/2005/gsr"\n'), '  xmlns:gmi="http://www.isotc211.org/2005/gmi"\n'), '  xmlns:srv="http://www.isotc211.org/2005/srv">\n'), '  <gmd:fileIdentifier>\n'), '    <gco:CharacterString>'), self.datasetID()), '</gco:CharacterString>\n'), '  </gmd:fileIdentifier>\n'), '  <gmd:language>\n'), '    <gmd:LanguageCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:LanguageCode" '), 'codeListValue="eng">eng</gmd:LanguageCode>\n'), '  </gmd:language>\n'), '  <gmd:characterSet>\n'), '    <gmd:MD_CharacterSetCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_CharacterSetCode" '), 'codeListValue="UTF8">UTF8</gmd:MD_CharacterSetCode>\n'), '  </gmd:characterSet>\n'), '  <gmd:hierarchyLevel>\n'), '    <gmd:MD_ScopeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_ScopeCode" '), 'codeListValue="dataset">dataset</gmd:MD_ScopeCode>\n'), '  </gmd:hierarchyLevel>\n'), '  <gmd:hierarchyLevel>\n'), '    <gmd:MD_ScopeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_ScopeCode" '), 'codeListValue="service">service</gmd:MD_ScopeCode>\n'), '  </gmd:hierarchyLevel>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:contact>\n', '    <gmd:CI_ResponsibleParty>\n'), '      <gmd:individualName>\n'), '        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminIndividualName)), '</gco:CharacterString>\n'), '      </gmd:individualName>\n'), '      <gmd:organisationName>\n'), '        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminInstitution)), '</gco:CharacterString>\n'), '      </gmd:organisationName>\n'), '      <gmd:contactInfo>\n'), '        <gmd:CI_Contact>\n'), '          <gmd:phone>\n'), '            <gmd:CI_Telephone>\n'), '              <gmd:voice>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminPhone)), '</gco:CharacterString>\n'), '              </gmd:voice>\n'), '            </gmd:CI_Telephone>\n'), '          </gmd:phone>\n'), '          <gmd:address>\n'), '            <gmd:CI_Address>\n'), '              <gmd:deliveryPoint>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminAddress)), '</gco:CharacterString>\n'), '              </gmd:deliveryPoint>\n'), '              <gmd:city>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminCity)), '</gco:CharacterString>\n'), '              </gmd:city>\n'), '              <gmd:administrativeArea>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminStateOrProvince)), '</gco:CharacterString>\n'), '              </gmd:administrativeArea>\n'), '              <gmd:postalCode>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminPostalCode)), '</gco:CharacterString>\n'), '              </gmd:postalCode>\n'), '              <gmd:country>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminCountry)), '</gco:CharacterString>\n'), '              </gmd:country>\n'), '              <gmd:electronicMailAddress>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminEmail)), '</gco:CharacterString>\n'), '              </gmd:electronicMailAddress>\n'), '            </gmd:CI_Address>\n'), '          </gmd:address>\n'), '        </gmd:CI_Contact>\n'), '      </gmd:contactInfo>\n'), '      <gmd:role>\n'), '        <gmd:CI_RoleCode codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_RoleCode" '), 'codeListValue="pointOfContact">pointOfContact</gmd:CI_RoleCode>\n'), '      </gmd:role>\n'), '    </gmd:CI_ResponsibleParty>\n'), '  </gmd:contact>\n'), '  <gmd:dateStamp>\n'), '    <gco:Date>'), eddCreationDate), '</gco:Date>\n'), '  </gmd:dateStamp>\n'), '  <gmd:metadataStandardName>\n'), '    <gco:CharacterString>ISO 19115-2 Geographic Information - Metadata Part 2 Extensions '), 'for Imagery and Gridded Data</gco:CharacterString>\n'), '  </gmd:metadataStandardName>\n'), '  <gmd:metadataStandardVersion>\n'), '    <gco:CharacterString>ISO 19115-2:2009(E)</gco:CharacterString>\n'), '  </gmd:metadataStandardVersion>\n'), '  <gmd:spatialRepresentationInfo>\n'), '    <gmd:MD_GridSpatialRepresentation>\n'), '      <gmd:numberOfDimensions>\n'), '        <gco:Integer>'), (J.add(J.add(2, ((0 if (timeEdv is None) else 1))), ((0 if ((altEdv is None) and (depthEdv is None)) else 1))))), '</gco:Integer>\n'), '      </gmd:numberOfDimensions>\n'), '      <gmd:axisDimensionProperties>\n'), '        <gmd:MD_Dimension>\n'), '          <gmd:dimensionName>\n'), '            <gmd:MD_DimensionNameTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_DimensionNameTypeCode" '), 'codeListValue="column">column</gmd:MD_DimensionNameTypeCode>\n'), '          </gmd:dimensionName>\n'), '          <gmd:dimensionSize gco:nilReason="unknown"/>\n'), '        </gmd:MD_Dimension>\n'), '      </gmd:axisDimensionProperties>\n'), '      <gmd:axisDimensionProperties>\n'), '        <gmd:MD_Dimension>\n'), '          <gmd:dimensionName>\n'), '            <gmd:MD_DimensionNameTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_DimensionNameTypeCode" '), 'codeListValue="row">row</gmd:MD_DimensionNameTypeCode>\n'), '          </gmd:dimensionName>\n'), '          <gmd:dimensionSize gco:nilReason="unknown"/>\n'), '        </gmd:MD_Dimension>\n'), '      </gmd:axisDimensionProperties>\n'), (('' if ((altEdv is None) and (depthEdv is None)) else '      <gmd:axisDimensionProperties>\n        <gmd:MD_Dimension>\n          <gmd:dimensionName>\n            <gmd:MD_DimensionNameTypeCode codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_DimensionNameTypeCode" codeListValue="vertical">vertical</gmd:MD_DimensionNameTypeCode>\n          </gmd:dimensionName>\n          <gmd:dimensionSize gco:nilReason="unknown"/>\n        </gmd:MD_Dimension>\n      </gmd:axisDimensionProperties>\n'))), (('' if (timeEdv is None) else '      <gmd:axisDimensionProperties>\n        <gmd:MD_Dimension>\n          <gmd:dimensionName>\n            <gmd:MD_DimensionNameTypeCode codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_DimensionNameTypeCode" codeListValue="temporal">temporal</gmd:MD_DimensionNameTypeCode>\n          </gmd:dimensionName>\n          <gmd:dimensionSize gco:nilReason="unknown"/>\n        </gmd:MD_Dimension>\n      </gmd:axisDimensionProperties>\n'))), '      <gmd:cellGeometry>\n'), '        <gmd:MD_CellGeometryCode codeList="" codeListValue="" codeSpace="" />\n'), '      </gmd:cellGeometry>\n'), '      <gmd:transformationParameterAvailability gco:nilReason="unknown"/>\n'), '    </gmd:MD_GridSpatialRepresentation>\n'), '  </gmd:spatialRepresentationInfo>\n'))
    iiDataIdentification = 0
    iiERDDAP = 1
    iiOPeNDAP = 2
    iiWMS = 3
    iiSubset = 4
    ii = 0
    while (ii <= iiSubset):
        try:
            if ((ii == iiWMS) and (J.call(self.accessibleViaWMS(), 'length') > 0)):
                continue
            if ((ii == iiSubset) and (J.call(self.accessibleViaSubset(), 'length') > 0)):
                continue
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:identificationInfo>\n', (('    <gmd:MD_DataIdentification id="DataIdentification">\n' if (ii == iiDataIdentification) else ('    <srv:SV_ServiceIdentification id="ERDDAP-tabledap">\n' if (ii == iiERDDAP) else ('    <srv:SV_ServiceIdentification id="OPeNDAP">\n' if (ii == iiOPeNDAP) else ('    <srv:SV_ServiceIdentification id="OGC-WMS">\n' if (ii == iiWMS) else ('    <srv:SV_ServiceIdentification id="search">\n' if (ii == iiSubset) else '    <gmd:ERROR id="ERROR">\n'))))))), '      <gmd:citation>\n'), '        <gmd:CI_Citation>\n'), '          <gmd:title>\n'), '            <gco:CharacterString>'), XML.encodeAsXML(self.title(language))), '</gco:CharacterString>\n'), '          </gmd:title>\n'), '          <gmd:date>\n'), '            <gmd:CI_Date>\n'), '              <gmd:date>\n'), '                <gco:Date>'), XML.encodeAsXML(dateCreated)), '</gco:Date>\n'), '              </gmd:date>\n'), '              <gmd:dateType>\n'), '                <gmd:CI_DateTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_DateTypeCode" '), 'codeListValue="creation">creation</gmd:CI_DateTypeCode>\n'), '              </gmd:dateType>\n'), '            </gmd:CI_Date>\n'), '          </gmd:date>\n'), ((J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:date>\n', '            <gmd:CI_Date>\n'), '              <gmd:date>\n'), '                <gco:Date>'), XML.encodeAsXML(dateIssued)), '</gco:Date>\n'), '              </gmd:date>\n'), '              <gmd:dateType>\n'), '                <gmd:CI_DateTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_DateTypeCode" '), 'codeListValue="issued">issued</gmd:CI_DateTypeCode>\n'), '              </gmd:dateType>\n'), '            </gmd:CI_Date>\n'), '          </gmd:date>\n') if String2.isSomething(dateIssued) else ''))), ((J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:identifier>\n', '            <gmd:MD_Identifier>\n'), '              <gmd:authority>\n'), '                <gmd:CI_Citation>\n'), '                  <gmd:title>\n'), '                    <gco:CharacterString>'), XML.encodeAsXML(domain)), '</gco:CharacterString>\n'), '                  </gmd:title>\n'), '                  <gmd:date gco:nilReason="inapplicable"/>\n'), '                </gmd:CI_Citation>\n'), '              </gmd:authority>\n'), '              <gmd:code>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(self.datasetID())), '</gco:CharacterString>\n'), '              </gmd:code>\n'), '            </gmd:MD_Identifier>\n'), '          </gmd:identifier>\n') if (ii == iiDataIdentification) else ''))), '          <gmd:citedResponsibleParty>\n'), '            <gmd:CI_ResponsibleParty>\n'), ((J.add(J.add(J.add(J.add('              <gmd:individualName>\n', '                <gco:CharacterString>'), XML.encodeAsXML(creatorName)), '</gco:CharacterString>\n'), '              </gmd:individualName>\n') if (String2.isSomething2(creatorName) and J.call(creatorType, 'matches', '(person|position)')) else '              <gmd:individualName gco:nilReason="missing"/>\n'))), '              <gmd:organisationName>\n'), '                <gco:CharacterString>'), XML.encodeAsXML((creatorName if (String2.isSomething2(creatorName) and J.call(creatorType, 'matches', '(group|institution)')) else institution))), '</gco:CharacterString>\n'), '              </gmd:organisationName>\n'), '              <gmd:contactInfo>\n'), '                <gmd:CI_Contact>\n'), ((J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('                  <gmd:address>\n', '                    <gmd:CI_Address>\n'), '                      <gmd:electronicMailAddress>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(creatorEmail)), '</gco:CharacterString>\n'), '                      </gmd:electronicMailAddress>\n'), '                    </gmd:CI_Address>\n'), '                  </gmd:address>\n') if String2.isSomething2(creatorEmail) else '                  <gmd:address gco:nilReason="missing"/>\n'))), '                  <gmd:onlineResource>\n'), '                    <gmd:CI_OnlineResource>\n'), '                      <gmd:linkage>\n'), '                        <gmd:URL>'), XML.encodeAsXML(infoUrl)), '</gmd:URL>\n'), '                      </gmd:linkage>\n'), '                      <gmd:protocol>\n'), '                        <gco:CharacterString>information</gco:CharacterString>\n'), '                      </gmd:protocol>\n'), '                      <gmd:applicationProfile>\n'), '                        <gco:CharacterString>web browser</gco:CharacterString>\n'), '                      </gmd:applicationProfile>\n'), '                      <gmd:name>\n'), '                        <gco:CharacterString>Background Information</gco:CharacterString>\n'), '                      </gmd:name>\n'), '                      <gmd:description>\n'), '                        <gco:CharacterString>Background information from the source</gco:CharacterString>\n'), '                      </gmd:description>\n'), '                      <gmd:function>\n'), '                        <gmd:CI_OnLineFunctionCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_OnLineFunctionCode" '), 'codeListValue="information">information</gmd:CI_OnLineFunctionCode>\n'), '                      </gmd:function>\n'), '                    </gmd:CI_OnlineResource>\n'), '                  </gmd:onlineResource>\n'), '                </gmd:CI_Contact>\n'), '              </gmd:contactInfo>\n'), '              <gmd:role>\n'), '                <gmd:CI_RoleCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_RoleCode" '), 'codeListValue="originator">originator</gmd:CI_RoleCode>\n'), '              </gmd:role>\n'), '            </gmd:CI_ResponsibleParty>\n'), '          </gmd:citedResponsibleParty>\n'))
            if ((contributorName is not None) or (contributorRole is not None)):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:citedResponsibleParty>\n', '            <gmd:CI_ResponsibleParty>\n'), '              <gmd:individualName gco:nilReason="missing"/>\n'), (('              <gmd:organisationName gco:nilReason="missing"/>\n' if (contributorName is None) else J.add(J.add(J.add(J.add('              <gmd:organisationName>\n', '                <gco:CharacterString>'), XML.encodeAsXML(contributorName)), '</gco:CharacterString>\n'), '              </gmd:organisationName>\n')))), (('              <gmd:contactInfo gco:nilReason="missing"/>\n' if (contributorEmail is None) else J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('              <gmd:contactInfo>\n', '                <gmd:CI_Contact>\n'), '                  <gmd:address>\n'), '                    <gmd:CI_Address>\n'), '                      <gmd:electronicMailAddress>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(contributorEmail)), '</gco:CharacterString>\n'), '                      </gmd:electronicMailAddress>\n'), '                    </gmd:CI_Address>\n'), '                  </gmd:address>\n'), '                </gmd:CI_Contact>\n'), '              </gmd:contactInfo>\n')))), '              <gmd:role>\n'), '                <gmd:CI_RoleCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_RoleCode" '), 'codeListValue="contributor">contributor</gmd:CI_RoleCode>\n'), '              </gmd:role>\n'), '            </gmd:CI_ResponsibleParty>\n'), '          </gmd:citedResponsibleParty>\n'))
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add('        </gmd:CI_Citation>\n', '      </gmd:citation>\n'), '      <gmd:abstract>\n'), '        <gco:CharacterString>'), XML.encodeAsXML(self.summary(language))), '</gco:CharacterString>\n'), '      </gmd:abstract>\n'))
            if (ii == iiDataIdentification):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add((('      <gmd:credit gco:nilReason="missing"/>\n' if (acknowledgement is None) else J.add(J.add(J.add(J.add('      <gmd:credit>\n', '        <gco:CharacterString>'), XML.encodeAsXML(acknowledgement)), '</gco:CharacterString>\n'), '      </gmd:credit>\n'))), '      <gmd:pointOfContact>\n'), '        <gmd:CI_ResponsibleParty>\n'), ((J.add(J.add(J.add(J.add('          <gmd:individualName>\n', '            <gco:CharacterString>'), XML.encodeAsXML(creatorName)), '</gco:CharacterString>\n'), '          </gmd:individualName>\n') if (String2.isSomething2(creatorName) and J.call(creatorType, 'matches', '(person|position)')) else '          <gmd:individualName gco:nilReason="missing"/>\n'))), '          <gmd:organisationName>\n'), '            <gco:CharacterString>'), XML.encodeAsXML((creatorName if (String2.isSomething2(creatorName) and J.call(creatorType, 'matches', '(group|institution)')) else institution))), '</gco:CharacterString>\n'), '          </gmd:organisationName>\n'), '          <gmd:contactInfo>\n'), '            <gmd:CI_Contact>\n'), (('              <gmd:address gco:nilReason="missing"/>\n' if (creatorEmail is None) else J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('              <gmd:address>\n', '                <gmd:CI_Address>\n'), '                  <gmd:electronicMailAddress>\n'), '                    <gco:CharacterString>'), XML.encodeAsXML(creatorEmail)), '</gco:CharacterString>\n'), '                  </gmd:electronicMailAddress>\n'), '                </gmd:CI_Address>\n'), '              </gmd:address>\n')))), '              <gmd:onlineResource>\n'), '                <gmd:CI_OnlineResource>\n'), '                  <gmd:linkage>\n'), '                    <gmd:URL>'), XML.encodeAsXML(infoUrl)), '</gmd:URL>\n'), '                  </gmd:linkage>\n'), '                  <gmd:protocol>\n'), '                    <gco:CharacterString>information</gco:CharacterString>\n'), '                  </gmd:protocol>\n'), '                  <gmd:applicationProfile>\n'), '                    <gco:CharacterString>web browser</gco:CharacterString>\n'), '                  </gmd:applicationProfile>\n'), '                  <gmd:name>\n'), '                    <gco:CharacterString>Background Information</gco:CharacterString>\n'), '                  </gmd:name>\n'), '                  <gmd:description>\n'), '                    <gco:CharacterString>Background information from the source</gco:CharacterString>\n'), '                  </gmd:description>\n'), '                  <gmd:function>\n'), '                    <gmd:CI_OnLineFunctionCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_OnLineFunctionCode" '), 'codeListValue="information">information</gmd:CI_OnLineFunctionCode>\n'), '                  </gmd:function>\n'), '                </gmd:CI_OnlineResource>\n'), '              </gmd:onlineResource>\n'), '            </gmd:CI_Contact>\n'), '          </gmd:contactInfo>\n'), '          <gmd:role>\n'), '            <gmd:CI_RoleCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_RoleCode" '), 'codeListValue="pointOfContact">pointOfContact</gmd:CI_RoleCode>\n'), '          </gmd:role>\n'), '        </gmd:CI_ResponsibleParty>\n'), '      </gmd:pointOfContact>\n'))
                if (keywords is not None):
                    kar = StringArray.fromCSVNoBlanks(keywords)
                    gcmdKeywords = J.new_StringArray()
                    i = (J.call(kar, 'size') - 1)
                    while (i >= 0):
                        try:
                            kari = J.call(kar, 'get', i)
                            if (J.call(kari, 'indexOf', ' > ') > 0):
                                J.call(gcmdKeywords, 'add', kari)
                                J.call(kar, 'remove', i)
                            elif (J.call(kari, 'indexOf', '_') > 0):
                                J.call(kar, 'remove', i)
                            elif ((J.call(kari, 'length') <= self.LONGEST_ONE_WORD_CF_STANDARD_NAMES) and (J.call(self.ONE_WORD_CF_STANDARD_NAMES, 'indexOf', kari) >= 0)):
                                J.call(kar, 'remove', i)
                        finally:
                            i -= 1
                    if (J.call(kar, 'size') > 0):
                        J.call(writer, 'write', '      <gmd:descriptiveKeywords>\n        <gmd:MD_Keywords>\n')
                        i = 0
                        while (i < J.call(kar, 'size')):
                            try:
                                J.call(writer, 'write', J.add(J.add(J.add(J.add('          <gmd:keyword>\n', '            <gco:CharacterString>'), XML.encodeAsXML(J.call(kar, 'get', i))), '</gco:CharacterString>\n'), '          </gmd:keyword>\n'))
                            finally:
                                i += 1
                        J.call(writer, 'write', '          <gmd:type>\n            <gmd:MD_KeywordTypeCode codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_KeywordTypeCode" codeListValue="theme">theme</gmd:MD_KeywordTypeCode>\n          </gmd:type>\n          <gmd:thesaurusName gco:nilReason="unknown"/>\n        </gmd:MD_Keywords>\n      </gmd:descriptiveKeywords>\n')
                    if (J.call(gcmdKeywords, 'size') > 0):
                        J.call(writer, 'write', '      <gmd:descriptiveKeywords>\n        <gmd:MD_Keywords>\n')
                        i = 0
                        while (i < J.call(gcmdKeywords, 'size')):
                            try:
                                J.call(writer, 'write', J.add(J.add(J.add(J.add('          <gmd:keyword>\n', '            <gco:CharacterString>'), XML.encodeAsXML(J.call(gcmdKeywords, 'get', i))), '</gco:CharacterString>\n'), '          </gmd:keyword>\n'))
                            finally:
                                i += 1
                        J.call(writer, 'write', '          <gmd:type>\n            <gmd:MD_KeywordTypeCode codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_KeywordTypeCode" codeListValue="theme">theme</gmd:MD_KeywordTypeCode>\n          </gmd:type>\n          <gmd:thesaurusName>\n            <gmd:CI_Citation>\n              <gmd:title>\n                <gco:CharacterString>GCMD Science Keywords</gco:CharacterString>\n              </gmd:title>\n              <gmd:date gco:nilReason="unknown"/>\n            </gmd:CI_Citation>\n          </gmd:thesaurusName>\n        </gmd:MD_Keywords>\n      </gmd:descriptiveKeywords>\n')
                if (project is not None):
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:descriptiveKeywords>\n', '        <gmd:MD_Keywords>\n'), '          <gmd:keyword>\n'), '            <gco:CharacterString>'), XML.encodeAsXML(project)), '</gco:CharacterString>\n'), '          </gmd:keyword>\n'), '          <gmd:type>\n'), '            <gmd:MD_KeywordTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_KeywordTypeCode" '), 'codeListValue="project">project</gmd:MD_KeywordTypeCode>\n'), '          </gmd:type>\n'), '          <gmd:thesaurusName gco:nilReason="unknown"/>\n'), '        </gmd:MD_Keywords>\n'), '      </gmd:descriptiveKeywords>\n'))
                if (J.call(standardNames, 'size') > 0):
                    J.call(writer, 'write', '      <gmd:descriptiveKeywords>\n        <gmd:MD_Keywords>\n')
                    sn = 0
                    while (sn < J.call(standardNames, 'size')):
                        try:
                            J.call(writer, 'write', J.add(J.add(J.add(J.add('          <gmd:keyword>\n', '            <gco:CharacterString>'), XML.encodeAsXML(J.call(standardNames, 'get', sn))), '</gco:CharacterString>\n'), '          </gmd:keyword>\n'))
                        finally:
                            sn += 1
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:type>\n', '            <gmd:MD_KeywordTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_KeywordTypeCode" '), 'codeListValue="theme">theme</gmd:MD_KeywordTypeCode>\n'), '          </gmd:type>\n'), '          <gmd:thesaurusName>\n'), '            <gmd:CI_Citation>\n'), '              <gmd:title>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(('CF' if (standardNameVocabulary is None) else standardNameVocabulary))), '</gco:CharacterString>\n'), '              </gmd:title>\n'), '              <gmd:date gco:nilReason="unknown"/>\n'), '            </gmd:CI_Citation>\n'), '          </gmd:thesaurusName>\n'), '        </gmd:MD_Keywords>\n'), '      </gmd:descriptiveKeywords>\n'))
                if (license is not None):
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:resourceConstraints>\n', '        <gmd:MD_LegalConstraints>\n'), '          <gmd:useLimitation>\n'), '            <gco:CharacterString>'), XML.encodeAsXML(license)), '</gco:CharacterString>\n'), '          </gmd:useLimitation>\n'), '        </gmd:MD_LegalConstraints>\n'), '      </gmd:resourceConstraints>\n'))
                if (project is not None):
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:aggregationInfo>\n', '        <gmd:MD_AggregateInformation>\n'), '          <gmd:aggregateDataSetName>\n'), '            <gmd:CI_Citation>\n'), '              <gmd:title>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(project)), '</gco:CharacterString>\n'), '              </gmd:title>\n'), '              <gmd:date gco:nilReason="inapplicable"/>\n'), '            </gmd:CI_Citation>\n'), '          </gmd:aggregateDataSetName>\n'), '          <gmd:associationType>\n'), '            <gmd:DS_AssociationTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:DS_AssociationTypeCode" '), 'codeListValue="largerWorkCitation">largerWorkCitation</gmd:DS_AssociationTypeCode>\n'), '          </gmd:associationType>\n'), '          <gmd:initiativeType>\n'), '            <gmd:DS_InitiativeTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:DS_InitiativeTypeCode" '), 'codeListValue="project">project</gmd:DS_InitiativeTypeCode>\n'), '          </gmd:initiativeType>\n'), '        </gmd:MD_AggregateInformation>\n'), '      </gmd:aggregationInfo>\n'))
                if (not J.call(self.CDM_OTHER, 'equals', self.cdmDataType(language))):
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:aggregationInfo>\n', '        <gmd:MD_AggregateInformation>\n'), '          <gmd:aggregateDataSetIdentifier>\n'), '            <gmd:MD_Identifier>\n'), '              <gmd:authority>\n'), '                <gmd:CI_Citation>\n'), '                  <gmd:title>\n'), '                    <gco:CharacterString>Unidata Common Data Model</gco:CharacterString>\n'), '                  </gmd:title>\n'), '                  <gmd:date gco:nilReason="inapplicable"/>\n'), '                </gmd:CI_Citation>\n'), '              </gmd:authority>\n'), '              <gmd:code>\n'), '                <gco:CharacterString>'), self.cdmDataType(language)), '</gco:CharacterString>\n'), '              </gmd:code>\n'), '            </gmd:MD_Identifier>\n'), '          </gmd:aggregateDataSetIdentifier>\n'), '          <gmd:associationType>\n'), '            <gmd:DS_AssociationTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:DS_AssociationTypeCode" '), 'codeListValue="largerWorkCitation">largerWorkCitation</gmd:DS_AssociationTypeCode>\n'), '          </gmd:associationType>\n'), '          <gmd:initiativeType>\n'), '            <gmd:DS_InitiativeTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:DS_InitiativeTypeCode" '), 'codeListValue="project">project</gmd:DS_InitiativeTypeCode>\n'), '          </gmd:initiativeType>\n'), '        </gmd:MD_AggregateInformation>\n'), '      </gmd:aggregationInfo>\n'))
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:language>\n', '        <gco:CharacterString>eng</gco:CharacterString>\n'), '      </gmd:language>\n'), '      <gmd:topicCategory>\n'), '        <gmd:MD_TopicCategoryCode>geoscientificInformation</gmd:MD_TopicCategoryCode>\n'), '      </gmd:topicCategory>\n'), '      <gmd:extent>\n'))
            elif (ii == iiERDDAP):
                J.call(writer, 'write', J.add(J.add(J.add('      <srv:serviceType>\n', '        <gco:LocalName>ERDDAP tabledap</gco:LocalName>\n'), '      </srv:serviceType>\n'), '      <srv:extent>\n'))
            elif (ii == iiOPeNDAP):
                J.call(writer, 'write', J.add(J.add(J.add('      <srv:serviceType>\n', '        <gco:LocalName>OPeNDAP</gco:LocalName>\n'), '      </srv:serviceType>\n'), '      <srv:extent>\n'))
            elif (ii == iiWMS):
                J.call(writer, 'write', J.add(J.add(J.add('      <srv:serviceType>\n', '        <gco:LocalName>Open Geospatial Consortium Web Map Service (WMS)</gco:LocalName>\n'), '      </srv:serviceType>\n'), '      <srv:extent>\n'))
            elif (ii == iiSubset):
                J.call(writer, 'write', J.add(J.add(J.add('      <srv:serviceType>\n', '        <gco:LocalName>ERDDAP Subset</gco:LocalName>\n'), '      </srv:serviceType>\n'), '      <srv:extent>\n'))
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('        <gmd:EX_Extent', ((' id="boundingExtent"' if (ii == iiDataIdentification) else ''))), '>\n'), '          <gmd:geographicElement>\n'), '            <gmd:EX_GeographicBoundingBox'), ((' id="boundingGeographicBoundingBox"' if (ii == iiDataIdentification) else ''))), '>\n'), '              <gmd:extentTypeCode>\n'), '                <gco:Boolean>1</gco:Boolean>\n'), '              </gmd:extentTypeCode>\n'), (('              <gmd:westBoundLongitude gco:nilReason="unknown" />\n' if Float.isNaN(lonMin) else J.add(J.add(J.add(J.add('              <gmd:westBoundLongitude>\n', '                <gco:Decimal>'), lonMin), '</gco:Decimal>\n'), '              </gmd:westBoundLongitude>\n')))), (('              <gmd:eastBoundLongitude gco:nilReason="unknown" />\n' if Float.isNaN(lonMax) else J.add(J.add(J.add(J.add('              <gmd:eastBoundLongitude>\n', '                <gco:Decimal>'), lonMax), '</gco:Decimal>\n'), '              </gmd:eastBoundLongitude>\n')))), (('              <gmd:southBoundLatitude gco:nilReason="unknown" />\n' if Float.isNaN(latMin) else J.add(J.add(J.add(J.add('              <gmd:southBoundLatitude>\n', '                <gco:Decimal>'), latMin), '</gco:Decimal>\n'), '              </gmd:southBoundLatitude>\n')))), (('              <gmd:northBoundLatitude gco:nilReason="unknown" />\n' if Float.isNaN(latMax) else J.add(J.add(J.add(J.add('              <gmd:northBoundLatitude>\n', '                <gco:Decimal>'), latMax), '</gco:Decimal>\n'), '              </gmd:northBoundLatitude>\n')))), '            </gmd:EX_GeographicBoundingBox>\n'), '          </gmd:geographicElement>\n'), (('' if (J.call(minTime, 'length') == 0) else J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:temporalElement>\n', '            <gmd:EX_TemporalExtent'), ((' id="boundingTemporalExtent"' if (ii == iiDataIdentification) else ''))), '>\n'), '              <gmd:extent>\n'), '                <gml:TimePeriod gml:id="'), (('DI' if (ii == iiDataIdentification) else ('ED' if (ii == iiERDDAP) else ('OD' if (ii == iiOPeNDAP) else ('WMS' if (ii == iiWMS) else ('SUB' if (ii == iiSubset) else 'ERROR'))))))), '_gmdExtent_timePeriod_id">\n'), '                  <gml:description>seconds</gml:description>\n'), '                  <gml:beginPosition>'), minTime), '</gml:beginPosition>\n'), (('                  <gml:endPosition indeterminatePosition="now" />\n' if (J.call(maxTime, 'length') == 0) else J.add(J.add('                  <gml:endPosition>', maxTime), '</gml:endPosition>\n')))), '                </gml:TimePeriod>\n'), '              </gmd:extent>\n'), '            </gmd:EX_TemporalExtent>\n'), '          </gmd:temporalElement>\n')))), (('' if (Double.isNaN(minVert) or Double.isNaN(maxVert)) else J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:verticalElement>\n', '            <gmd:EX_VerticalExtent>\n'), '              <gmd:minimumValue><gco:Real>'), minVert), '</gco:Real></gmd:minimumValue>\n'), '              <gmd:maximumValue><gco:Real>'), maxVert), '</gco:Real></gmd:maximumValue>\n'), '              <gmd:verticalCRS gco:nilReason="missing"/>\n'), '            </gmd:EX_VerticalExtent>\n'), '          </gmd:verticalElement>\n')))), '        </gmd:EX_Extent>\n'))
            if (ii == iiDataIdentification):
                J.call(writer, 'write', '      </gmd:extent>\n    </gmd:MD_DataIdentification>\n')
            if (ii == iiERDDAP):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      </srv:extent>\n', '      <srv:couplingType>\n'), '        <srv:SV_CouplingType '), 'codeList="https://data.noaa.gov/ISO19139/resources/codeList.xml#SV_CouplingType" '), 'codeListValue="tight">tight</srv:SV_CouplingType>\n'), '      </srv:couplingType>\n'), '      <srv:containsOperations>\n'), '        <srv:SV_OperationMetadata>\n'), '          <srv:operationName>\n'), '            <gco:CharacterString>ERDDAPtabledapDatasetQueryAndAccess</gco:CharacterString>\n'), '          </srv:operationName>\n'), '          <srv:DCP gco:nilReason="unknown"/>\n'), '          <srv:connectPoint>\n'), '            <gmd:CI_OnlineResource>\n'), '              <gmd:linkage>\n'), '                <gmd:URL>'), XML.encodeAsXML(datasetUrl)), '</gmd:URL>\n'), '              </gmd:linkage>\n'), '              <gmd:protocol>\n'), '                <gco:CharacterString>ERDDAP:tabledap</gco:CharacterString>\n'), '              </gmd:protocol>\n'), '              <gmd:name>\n'), '                <gco:CharacterString>ERDDAP-tabledap</gco:CharacterString>\n'), '              </gmd:name>\n'), '              <gmd:description>\n'), "                <gco:CharacterString>ERDDAP's tabledap service (a flavor of OPeNDAP) "), 'for tabular (sequence) data. Add different extensions '), '(e.g., .html, .graph, .das, .dds) to the base URL for different purposes.</gco:CharacterString>\n'), '              </gmd:description>\n'), '              <gmd:function>\n'), '                <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="download">download</gmd:CI_OnLineFunctionCode>\n'), '              </gmd:function>\n'), '            </gmd:CI_OnlineResource>\n'), '          </srv:connectPoint>\n'), '        </srv:SV_OperationMetadata>\n'), '      </srv:containsOperations>\n'), '      <srv:operatesOn xlink:href="#DataIdentification"/>\n'), '    </srv:SV_ServiceIdentification>\n'))
            if (ii == iiOPeNDAP):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      </srv:extent>\n', '      <srv:couplingType>\n'), '        <srv:SV_CouplingType '), 'codeList="https://data.noaa.gov/ISO19139/resources/codeList.xml#SV_CouplingType" '), 'codeListValue="tight">tight</srv:SV_CouplingType>\n'), '      </srv:couplingType>\n'), '      <srv:containsOperations>\n'), '        <srv:SV_OperationMetadata>\n'), '          <srv:operationName>\n'), '            <gco:CharacterString>OPeNDAPDatasetQueryAndAccess</gco:CharacterString>\n'), '          </srv:operationName>\n'), '          <srv:DCP gco:nilReason="unknown"/>\n'), '          <srv:connectPoint>\n'), '            <gmd:CI_OnlineResource>\n'), '              <gmd:linkage>\n'), '                <gmd:URL>'), XML.encodeAsXML(datasetUrl)), '</gmd:URL>\n'), '              </gmd:linkage>\n'), '              <gmd:protocol>\n'), '                <gco:CharacterString>OPeNDAP:OPeNDAP</gco:CharacterString>\n'), '              </gmd:protocol>\n'), '              <gmd:name>\n'), '                <gco:CharacterString>OPeNDAP</gco:CharacterString>\n'), '              </gmd:name>\n'), '              <gmd:description>\n'), '                <gco:CharacterString>An OPeNDAP service for tabular (sequence) data. '), 'Add different extensions (e.g., .html, .das, .dds) to the '), 'base URL for different purposes.</gco:CharacterString>\n'), '              </gmd:description>\n'), '              <gmd:function>\n'), '                <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="download">download</gmd:CI_OnLineFunctionCode>\n'), '              </gmd:function>\n'), '            </gmd:CI_OnlineResource>\n'), '          </srv:connectPoint>\n'), '        </srv:SV_OperationMetadata>\n'), '      </srv:containsOperations>\n'), '      <srv:operatesOn xlink:href="#DataIdentification"/>\n'), '    </srv:SV_ServiceIdentification>\n'))
            if (ii == iiWMS):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      </srv:extent>\n', '      <srv:couplingType>\n'), '        <srv:SV_CouplingType '), 'codeList="https://data.noaa.gov/ISO19139/resources/codeList.xml#SV_CouplingType" '), 'codeListValue="tight">tight</srv:SV_CouplingType>\n'), '      </srv:couplingType>\n'), '      <srv:containsOperations>\n'), '        <srv:SV_OperationMetadata>\n'), '          <srv:operationName>\n'), '            <gco:CharacterString>GetCapabilities</gco:CharacterString>\n'), '          </srv:operationName>\n'), '          <srv:DCP gco:nilReason="unknown"/>\n'), '          <srv:connectPoint>\n'), '            <gmd:CI_OnlineResource>\n'), '              <gmd:linkage>\n'), '                <gmd:URL>'), XML.encodeAsXML(J.add(wmsUrl, '?service=WMS&version=1.3.0&request=GetCapabilities'))), '</gmd:URL>\n'), '              </gmd:linkage>\n'), '              <gmd:protocol>\n'), '                <gco:CharacterString>OGC:WMS</gco:CharacterString>\n'), '              </gmd:protocol>\n'), '              <gmd:name>\n'), '                <gco:CharacterString>OGC-WMS</gco:CharacterString>\n'), '              </gmd:name>\n'), '              <gmd:description>\n'), '                <gco:CharacterString>Open Geospatial Consortium Web Map Service (WMS)</gco:CharacterString>\n'), '              </gmd:description>\n'), '              <gmd:function>\n'), '                <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="download">download</gmd:CI_OnLineFunctionCode>\n'), '              </gmd:function>\n'), '            </gmd:CI_OnlineResource>\n'), '          </srv:connectPoint>\n'), '        </srv:SV_OperationMetadata>\n'), '      </srv:containsOperations>\n'), '      <srv:operatesOn xlink:href="#DataIdentification"/>\n'), '    </srv:SV_ServiceIdentification>\n'))
            if (ii == iiSubset):
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      </srv:extent>\n', '      <srv:couplingType>\n'), '        <srv:SV_CouplingType '), 'codeList="https://data.noaa.gov/ISO19139/resources/codeList.xml#SV_CouplingType" '), 'codeListValue="tight">tight</srv:SV_CouplingType>\n'), '      </srv:couplingType>\n'), '      <srv:containsOperations>\n'), '        <srv:SV_OperationMetadata>\n'), '          <srv:operationName>\n'), '            <gco:CharacterString>ERDDAP_Subset</gco:CharacterString>\n'), '          </srv:operationName>\n'), '          <srv:DCP gco:nilReason="unknown"/>\n'), '          <srv:connectPoint>\n'), '            <gmd:CI_OnlineResource>\n'), '              <gmd:linkage>\n'), '                <gmd:URL>'), XML.encodeAsXML(datasetUrl)), '.subset</gmd:URL>\n'), '              </gmd:linkage>\n'), '              <gmd:protocol>\n'), '                <gco:CharacterString>search</gco:CharacterString>\n'), '              </gmd:protocol>\n'), '              <gmd:name>\n'), '                <gco:CharacterString>Subset</gco:CharacterString>\n'), '              </gmd:name>\n'), '              <gmd:description>\n'), '                <gco:CharacterString>Web page to facilitate selecting subsets of the dataset</gco:CharacterString>\n'), '              </gmd:description>\n'), '              <gmd:function>\n'), '                <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="download">download</gmd:CI_OnLineFunctionCode>\n'), '              </gmd:function>\n'), '            </gmd:CI_OnlineResource>\n'), '          </srv:connectPoint>\n'), '        </srv:SV_OperationMetadata>\n'), '      </srv:containsOperations>\n'), '      <srv:operatesOn xlink:href="#DataIdentification"/>\n'), '    </srv:SV_ServiceIdentification>\n'))
            J.call(writer, 'write', '  </gmd:identificationInfo>\n')
        finally:
            ii += 1
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:contentInfo>\n', '    <gmi:MI_CoverageDescription>\n'), '      <gmd:attributeDescription gco:nilReason="unknown"/>\n'), '      <gmd:contentType>\n'), '        <gmd:MD_CoverageContentTypeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_CoverageContentTypeCode" '), 'codeListValue="physicalMeasurement">physicalMeasurement</gmd:MD_CoverageContentTypeCode>\n'), '      </gmd:contentType>\n'))
    for edv in self.dataVariables:
        if ((((edv == lonEdv) or (edv == latEdv)) or (edv == altEdv)) or (edv == depthEdv)):
            continue
        tUnits = (None if testMinimalMetadata else J.call(edv, 'ucumUnits'))
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('      <gmd:dimension>\n', '        <gmd:MD_Band>\n'), '          <gmd:sequenceIdentifier>\n'), '            <gco:MemberName>\n'), '              <gco:aName>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(J.call(edv, 'destinationName'))), '</gco:CharacterString>\n'), '              </gco:aName>\n'), '              <gco:attributeType>\n'), '                <gco:TypeName>\n'), '                  <gco:aName>\n'), '                    <gco:CharacterString>'), J.call(edv, 'destinationDataType')), '</gco:CharacterString>\n'), '                  </gco:aName>\n'), '                </gco:TypeName>\n'), '              </gco:attributeType>\n'), '            </gco:MemberName>\n'), '          </gmd:sequenceIdentifier>\n'), '          <gmd:descriptor>\n'), '            <gco:CharacterString>'), XML.encodeAsXML(J.call(edv, 'longName'))), '</gco:CharacterString>\n'), '          </gmd:descriptor>\n'), (('' if (tUnits is None) else J.add(J.add('          <gmd:units xlink:href="https://unitsofmeasure.org/ucum.html#', XML.encodeAsHTMLAttribute(SSR.minimalPercentEncode(J.call(edv, 'ucumUnits')))), '"/>\n')))), '        </gmd:MD_Band>\n'), '      </gmd:dimension>\n'))
    J.call(writer, 'write', '    </gmi:MI_CoverageDescription>\n  </gmd:contentInfo>\n')
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:distributionInfo>\n', '    <gmd:MD_Distribution>\n'), '      <gmd:distributor>\n'), '        <gmd:MD_Distributor>\n'), '          <gmd:distributorContact>\n'), '            <gmd:CI_ResponsibleParty>\n'), '              <gmd:individualName>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminIndividualName)), '</gco:CharacterString>\n'), '              </gmd:individualName>\n'), '              <gmd:organisationName>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminInstitution)), '</gco:CharacterString>\n'), '              </gmd:organisationName>\n'), '              <gmd:contactInfo>\n'), '                <gmd:CI_Contact>\n'), '                  <gmd:phone>\n'), '                    <gmd:CI_Telephone>\n'), '                      <gmd:voice>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminPhone)), '</gco:CharacterString>\n'), '                      </gmd:voice>\n'), '                    </gmd:CI_Telephone>\n'), '                  </gmd:phone>\n'), '                  <gmd:address>\n'), '                    <gmd:CI_Address>\n'), '                      <gmd:deliveryPoint>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminAddress)), '</gco:CharacterString>\n'), '                      </gmd:deliveryPoint>\n'), '                      <gmd:city>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminCity)), '</gco:CharacterString>\n'), '                      </gmd:city>\n'), '                      <gmd:administrativeArea>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminStateOrProvince)), '</gco:CharacterString>\n'), '                      </gmd:administrativeArea>\n'), '                      <gmd:postalCode>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminPostalCode)), '</gco:CharacterString>\n'), '                      </gmd:postalCode>\n'), '                      <gmd:country>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminCountry)), '</gco:CharacterString>\n'), '                      </gmd:country>\n'), '                      <gmd:electronicMailAddress>\n'), '                        <gco:CharacterString>'), XML.encodeAsXML(EDStatic.config.adminEmail)), '</gco:CharacterString>\n'), '                      </gmd:electronicMailAddress>\n'), '                    </gmd:CI_Address>\n'), '                  </gmd:address>\n'), '                </gmd:CI_Contact>\n'), '              </gmd:contactInfo>\n'), '              <gmd:role>\n'), '                <gmd:CI_RoleCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:CI_RoleCode" '), 'codeListValue="distributor">distributor</gmd:CI_RoleCode>\n'), '              </gmd:role>\n'), '            </gmd:CI_ResponsibleParty>\n'), '          </gmd:distributorContact>\n'), '          <gmd:distributorFormat>\n'), '            <gmd:MD_Format>\n'), '              <gmd:name>\n'), '                <gco:CharacterString>OPeNDAP</gco:CharacterString>\n'), '              </gmd:name>\n'), '              <gmd:version>\n'), '                <gco:CharacterString>'), XML.encodeAsXML(EDStatic.dapVersion)), '</gco:CharacterString>\n'), '              </gmd:version>\n'), '            </gmd:MD_Format>\n'), '          </gmd:distributorFormat>\n'), '          <gmd:distributorTransferOptions>\n'), '            <gmd:MD_DigitalTransferOptions>\n'), '              <gmd:onLine>\n'), '                <gmd:CI_OnlineResource>\n'), '                  <gmd:linkage>\n'), '                    <gmd:URL>'), XML.encodeAsXML(datasetUrl)), '.html</gmd:URL>\n'), '                  </gmd:linkage>\n'), '                  <gmd:protocol>\n'), '                    <gco:CharacterString>order</gco:CharacterString>\n'), '                  </gmd:protocol>\n'), '                  <gmd:name>\n'), '                    <gco:CharacterString>Data Subset Form</gco:CharacterString>\n'), '                  </gmd:name>\n'), '                  <gmd:description>\n'), "                    <gco:CharacterString>ERDDAP's version of the OPeNDAP .html web page for this dataset. "), 'Specify a subset of the dataset and download the data via OPeNDAP '), 'or in many different file types.</gco:CharacterString>\n'), '                  </gmd:description>\n'), '                  <gmd:function>\n'), '                    <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="download">download</gmd:CI_OnLineFunctionCode>\n'), '                  </gmd:function>\n'), '                </gmd:CI_OnlineResource>\n'), '              </gmd:onLine>\n'), '            </gmd:MD_DigitalTransferOptions>\n'), '          </gmd:distributorTransferOptions>\n'), (('' if (J.call(self.accessibleViaMAG(), 'length') > 0) else J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('          <gmd:distributorTransferOptions>\n', '            <gmd:MD_DigitalTransferOptions>\n'), '              <gmd:onLine>\n'), '                <gmd:CI_OnlineResource>\n'), '                  <gmd:linkage>\n'), '                    <gmd:URL>'), XML.encodeAsXML(datasetUrl)), '.graph</gmd:URL>\n'), '                  </gmd:linkage>\n'), '                  <gmd:protocol>\n'), '                    <gco:CharacterString>order</gco:CharacterString>\n'), '                  </gmd:protocol>\n'), '                  <gmd:name>\n'), '                    <gco:CharacterString>Make-A-Graph Form</gco:CharacterString>\n'), '                  </gmd:name>\n'), '                  <gmd:description>\n'), "                    <gco:CharacterString>ERDDAP's Make-A-Graph .html web page for this dataset. "), 'Create an image with a map or graph of a subset of the data.</gco:CharacterString>\n'), '                  </gmd:description>\n'), '                  <gmd:function>\n'), '                    <gmd:CI_OnLineFunctionCode '), 'codeList="http://www.isotc211.org/2005/resources/Codelist/gmxCodelists.xml#CI_OnLineFunctionCode" '), 'codeListValue="mapDigital">mapDigital</gmd:CI_OnLineFunctionCode>\n'), '                  </gmd:function>\n'), '                </gmd:CI_OnlineResource>\n'), '              </gmd:onLine>\n'), '            </gmd:MD_DigitalTransferOptions>\n'), '          </gmd:distributorTransferOptions>\n')))), '        </gmd:MD_Distributor>\n'), '      </gmd:distributor>\n'), '    </gmd:MD_Distribution>\n'), '  </gmd:distributionInfo>\n'))
    if (history is not None):
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:dataQualityInfo>\n', '    <gmd:DQ_DataQuality>\n'), '      <gmd:scope>\n'), '        <gmd:DQ_Scope>\n'), '          <gmd:level>\n'), '            <gmd:MD_ScopeCode '), 'codeList="https://data.noaa.gov/resources/iso19139/schema/resources/Codelist/gmxCodelists.xml#gmd:MD_ScopeCode" '), 'codeListValue="dataset">dataset</gmd:MD_ScopeCode>\n'), '          </gmd:level>\n'), '        </gmd:DQ_Scope>\n'), '      </gmd:scope>\n'), '      <gmd:lineage>\n'), '        <gmd:LI_Lineage>\n'), '          <gmd:statement>\n'), '            <gco:CharacterString>'), XML.encodeAsXML(history)), '</gco:CharacterString>\n'), '          </gmd:statement>\n'), '        </gmd:LI_Lineage>\n'), '      </gmd:lineage>\n'), '    </gmd:DQ_DataQuality>\n'), '  </gmd:dataQualityInfo>\n'))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  <gmd:metadataMaintenance>\n', '    <gmd:MD_MaintenanceInformation>\n'), '      <gmd:maintenanceAndUpdateFrequency gco:nilReason="unknown"/>\n'), '      <gmd:maintenanceNote>\n'), '        <gco:CharacterString>This record was created from dataset metadata by ERDDAP Version '), EDStatic.erddapVersion), '</gco:CharacterString>\n'), '      </gmd:maintenanceNote>\n'), '    </gmd:MD_MaintenanceInformation>\n'), '  </gmd:metadataMaintenance>\n'), '</gmi:MI_Metadata>\n'))


def getJsonldInfo(self, tType, gatts):
    s = ('Person' if J.call('person', 'equals', J.call(gatts, 'getString', J.add(tType, '_type'))) else 'Organization')
    sb = J.new_StringBuilder(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(',\n', '  '), String2.toJson65536(tType)), ': {\n'), '    "@type": '), String2.toJson65536(s)), ',\n'), '    "name": '), String2.toJson65536(J.call(gatts, 'getString', J.add(tType, '_name')))))
    s = J.call(gatts, 'getString', J.add(tType, '_email'))
    if String2.isSomething(s):
        J.call(sb, 'append', J.add(J.add(',\n', '    "email": '), String2.toJson65536(s)))
    s = J.call(gatts, 'getString', J.add(tType, '_url'))
    if String2.isSomething(s):
        J.call(sb, 'append', J.add(J.add(',\n', '    "sameAs": '), String2.toJson65536(s)))
    J.call(sb, 'append', J.add('\n', '  }'))
    return J.call(sb, 'toString')


def theSchemaDotOrgDatasetJson(self, request, loggedInAs, language, writer, edd):
    baseUrl = EDStatic.preferredErddapUrl
    gatts = J.call(J.call(edd, 'combinedGlobalAttributes'), 'toAttributes', language)
    ts = None
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('{\n', '  "@context":  {\n'), '    "@language": "'), J.call(TranslateMessages.languageCodeList, 'get', language)), '",\n'), '    "@vocab": "https://schema.org/",\n'), '    "sc": "https://schema.org/",\n'), '    "cr": "http://mlcommons.org/croissant/",\n'), '    "rai": "http://mlcommons.org/croissant/RAI/",\n'), '    "dct": "http://purl.org/dc/terms/",\n'), '    "citeAs": "cr:citeAs",\n'), '    "column": "cr:column",\n'), '    "conformsTo": "dct:conformsTo",\n'), '    "data": {\n'), '      "@id": "cr:data",\n'), '      "@type": "@json"\n'), '    },\n'), '    "dataType": {\n'), '      "@id": "cr:dataType",\n'), '      "@type": "@vocab"\n'), '    },\n'), '    "examples": {\n'), '      "@id": "cr:examples",\n'), '      "@type": "@json"\n'), '    },\n'), '    "extract": "cr:extract",\n'), '    "field": "cr:field",\n'), '    "fileProperty": "cr:fileProperty",\n'), '    "fileObject": "cr:fileObject",\n'), '    "fileSet": "cr:fileSet",\n'), '    "format": "cr:format",\n'), '    "includes": "cr:includes",\n'), '    "isLiveDataset": "cr:isLiveDataset",\n'), '    "jsonPath": "cr:jsonPath",\n'), '    "key": "cr:key",\n'), '    "md5": "cr:md5",\n'), '    "parentField": "cr:parentField",\n'), '    "path": "cr:path",\n'), '    "recordSet": "cr:recordSet",\n'), '    "references": "cr:references",\n'), '    "regex": "cr:regex",\n'), '    "repeated": "cr:repeated",\n'), '    "replace": "cr:replace",\n'), '    "separator": "cr:separator",\n'), '    "source": "cr:source",\n'), '    "subField": "cr:subField",\n'), '    "transform": "cr:transform"'), '  },\n'), '  "@type": "sc:Dataset",\n'), '  "conformsTo": "http://mlcommons.org/croissant/1.0",\n'), '  "name": '), String2.toJson65536(J.call(edd, 'title', language))), ',\n'), '  "headline": '), String2.toJson65536(J.call(edd, 'datasetID'))), ',\n'))
    if J.call(edd, 'accessibleViaFiles'):
        J.call(writer, 'write', '  "isLiveDataset": true,\n')
        J.call(writer, 'write', '  "distribution": [\n')
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  {\n', '    "@type": "cr:FileObject",\n'), '    "@id": "manifest",\n'), '    "name": "manifest",\n'), '    "description": "Manifest file containing the list of all data files.",\n'), '    "contentUrl": '), String2.toJson65536(J.add(J.add(J.add(EDStatic.erddapUrl(request, loggedInAs, language), '/files/'), J.call(edd, 'datasetID')), '.manifest'))), ',\n'), '    "encodingFormat": "text/csv"\n'), '  },\n'))
        J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  {\n', '    "@type": "cr:FileSet",\n'), '    "@id": "files",\n'), '    "name": "files",\n'), '    "description": "The set of data files.",\n'), '    "containedIn": { "@id": "manifest" },\n'), '    "encodingFormat": "*/*",\n'), '    "includes": "*"\n'), '  }\n'))
        J.call(writer, 'write', '  ],\n')
    try:
        J.call(writer, 'write', '  "recordSet": [\n    {\n      "@type": "cr:RecordSet",\n      "@id": "default",\n      "name": "default",\n      "field": [\n')
        if J.instanceof(grid := edd, 'EDDGrid'):
            i = 0
            while (i < J.field(J.call(grid, 'axisVariables'), 'length')):
                try:
                    axisVariable = J.call(grid, 'axisVariables')[i]
                    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('        {\n', '          "@type": "cr:Field",\n'), '          "@id": "default/'), J.call(axisVariable, 'destinationName')), '",\n'), '          "description": "'), J.call(axisVariable, 'longName')), '",\n'), '          "dataType": "'), self.variableTypeToSchemaType(J.call(axisVariable, 'destinationDataType'))), '",\n'), '          "source": {\n'), '            "fileSet": {\n'), '              "@id": "files"\n'), '            },\n'), '            "extract": {\n'), '              "column": '), String2.toJson65536(J.call(axisVariable, 'sourceName'))), '\n'), '            }\n'), '          }\n'), '        }'), (('' if ((i == (J.field(J.call(grid, 'axisVariables'), 'length') - 1)) and (J.field(J.call(grid, 'dataVariables'), 'length') == 0)) else ','))), '\n'))
                finally:
                    i += 1
        i = 0
        while (i < J.field(J.call(edd, 'dataVariables'), 'length')):
            try:
                dataVariable = J.call(edd, 'dataVariables')[i]
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('        {\n', '          "@type": "cr:Field",\n'), '          "@id": "default/'), J.call(dataVariable, 'destinationName')), '",\n'), '          "description": "'), J.call(dataVariable, 'longName')), '",\n'), '          "dataType": "'), self.variableTypeToSchemaType(J.call(dataVariable, 'destinationDataType'))), '",\n'), '          "source": {\n'), '            "fileSet": {\n'), '              "@id": "files"\n'), '            },\n'), '            "extract": {\n'), '              "column": '), String2.toJson65536(J.call(dataVariable, 'sourceName'))), '\n'), '            }\n'), '          }\n'), '        }'), (('' if (i == (J.field(J.call(edd, 'dataVariables'), 'length') - 1)) else ','))), '\n'))
            finally:
                i += 1
        J.call(writer, 'write', '      ]\n')
        J.call(writer, 'write', '    }\n')
        J.call(writer, 'write', '  ],\n')
    except Exception as e:
        String2.log(J.add(J.add(J.add('Error generating RecordSet for dataset: ', J.call(edd, 'datasetID')), '\n'), J.call(e, 'getMessage')))
    names = J.call(gatts, 'getNames')
    sb = J.new_StringBuilder(J.call(edd, 'summary', language))
    for tName in names:
        if (((((((((J.call(tName, 'startsWith', 'creator_') or J.call(tName, 'startsWith', 'publisher_')) or J.call(tName, 'equals', 'date_created')) or J.call(tName, 'equals', 'date_issued')) or J.call(tName, 'equals', 'date_modified')) or J.call(tName, 'equals', 'keywords')) or J.call(tName, 'equals', 'license')) or J.call(tName, 'equals', 'product_version')) or J.call(tName, 'equals', 'summary')) or J.call(tName, 'equals', 'title')):
            continue
        J.call(sb, 'append', J.add(J.add(J.add('\n', tName), '='), J.call(gatts, 'getString', tName)))
    J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add('  "description": ', String2.toJson65536(J.call(sb, 'toString'))), ',\n'), '  "url": '), String2.toJson65536(J.add(J.add(J.add(J.add(J.add(baseUrl, '/'), (('griddap' if J.instanceof(edd, 'EDDGrid') else 'tabledap'))), '/'), J.call(edd, 'datasetID')), '.html'))), ',\n'), '  "includedInDataCatalog": {\n'), '    "@type": "DataCatalog",\n'), '    "name": '), String2.toJson65536(J.add('ERDDAP Data Server at ', EDStatic.config.adminInstitution))), ',\n'), '    "sameAs": '), String2.toJson65536(baseUrl)), '\n'), '  },\n'))
    J.call(writer, 'write', '  "keywords": [\n')
    keywords = J.call(edd, 'keywords', language)
    i = 0
    while (i < J.field(keywords, 'length')):
        try:
            J.call(writer, 'write', J.add(J.add(J.add('    ', String2.toJson65536(keywords[i])), ((',' if (i < (J.field(keywords, 'length') - 1)) else ''))), '\n'))
        finally:
            i += 1
    J.call(writer, 'write', '  ],\n')
    if String2.isSomething(J.call(gatts, 'getString', 'license')):
        J.call(writer, 'write', J.add(J.add('  "license": ', String2.toJson65536(J.call(gatts, 'getString', 'license'))), ',\n'))
    temporalCoverage = ''
    edv = J.new_ArrayList()
    arr = None
    nAxisVariables = 0
    if J.instanceof(eddGrid := edd, 'EDDGrid'):
        arr = J.call(eddGrid, 'axisVariables')
        nAxisVariables = J.field(arr, 'length')
        J.call(edv, 'addAll', Arrays.asList(arr))
    arr = J.call(edd, 'dataVariables')
    J.call(edv, 'addAll', Arrays.asList(arr))
    J.call(writer, 'write', '  "variableMeasured": [\n')
    i = 0
    while (i < J.call(edv, 'size')):
        try:
            atts = J.call(J.call(J.call(edv, 'get', i), 'combinedAttributes'), 'toAttributes', language)
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add((('' if (i == 0) else ',\n')), '    {\n'), '      "@type": "PropertyValue",\n'), '      "name": '), String2.toJson65536(J.call(J.call(edv, 'get', i), 'destinationName'))), ',\n'), '      "alternateName": '), String2.toJson65536(J.call(J.call(edv, 'get', i), 'longName'))), ',\n'), '      "description": '), String2.toJson65536(J.call(J.call(edv, 'get', i), 'longName'))), ',\n'), '      "valueReference": [\n'), '        {\n'), '          "@type": "PropertyValue",\n'), '          "name": "axisOrDataVariable",\n'), '          "value": "'), (('axis' if (i < nAxisVariables) else 'data'))), '"\n'), '        }'))
            names = J.call(atts, 'getNames')
            for tName in names:
                if (J.call(tName, 'equals', 'actual_range') or J.call(tName, 'equals', 'units')):
                    continue
                pa = J.call(atts, 'get', tName)
                J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(',\n', '        {\n'), '          "@type": "PropertyValue",\n'), '          "name": '), String2.toJson65536(tName)), ',\n'), '          "value": '), ((String2.toJson65536(J.call(pa, 'getString', 0)) if (J.instanceof(pa, 'StringArray') or J.instanceof(pa, 'CharArray')) else String2.toJson(J.call(pa, 'getNiceDouble', 0))))), '\n'), '        }'))
            J.call(writer, 'write', J.add('\n', '      ]'))
            if J.call(EDV.TIME_NAME, 'equals', J.call(J.call(edv, 'get', i), 'destinationName')):
                maxValue = J.call(J.call(edv, 'get', i), 'destinationMaxString')
                if (J.call(maxValue, 'length') > 0):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "maxValue": '), String2.toJson65536(maxValue)))
                minValue = J.call(J.call(edv, 'get', i), 'destinationMinString')
                if (J.call(minValue, 'length') > 0):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "minValue": '), String2.toJson65536(minValue)))
                    if (J.call(maxValue, 'length') > 0):
                        temporalCoverage = J.add(J.add(',\n', '  "temporalCoverage": '), String2.toJson65536(J.add(J.add(minValue, '/'), maxValue)))
                J.call(writer, 'write', J.add(',\n', '      "propertyID": "time"'))
            else:
                maxValue = J.call(J.call(edv, 'get', i), 'destinationMaxDouble')
                if (not Double.isNaN(maxValue)):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "maxValue": '), String2.toJson(maxValue)))
                minValue = J.call(J.call(edv, 'get', i), 'destinationMinDouble')
                if (not Double.isNaN(minValue)):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "minValue": '), String2.toJson(minValue)))
                stdName = J.call(atts, 'getString', 'standard_name')
                if String2.isSomething(stdName):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "propertyID": '), String2.toJson65536(stdName)))
                if String2.isSomething(J.call(J.call(edv, 'get', i), 'units')):
                    J.call(writer, 'write', J.add(J.add(',\n', '      "unitText": '), String2.toJson65536(J.call(J.call(edv, 'get', i), 'units'))))
            J.call(writer, 'write', J.add('\n', '    }'))
        finally:
            i += 1
    J.call(writer, 'write', J.add('\n', '  ]'))
    if String2.isSomething(J.call(gatts, 'getString', 'creator_name')):
        J.call(writer, 'write', self.getJsonldInfo('creator', gatts))
    if String2.isSomething(J.call(gatts, 'getString', 'publisher_name')):
        J.call(writer, 'write', self.getJsonldInfo('publisher', gatts))
    ts = J.call(gatts, 'getString', 'date_created')
    if (String2.isSomething(ts) and J.call(ts, 'matches', '[0-9]{4}-[0-9]{2}.*')):
        J.call(writer, 'write', J.add(J.add(',\n', '  "dateCreated": '), String2.toJson65536(ts)))
    ts = J.call(gatts, 'getString', 'date_issued')
    if (String2.isSomething(ts) and J.call(ts, 'matches', '[0-9]{4}-[0-9]{2}.*')):
        J.call(writer, 'write', J.add(J.add(',\n', '  "datePublished": '), String2.toJson65536(ts)))
    ts = J.call(gatts, 'getString', 'date_modified')
    if (String2.isSomething(ts) and J.call(ts, 'matches', '[0-9]{4}-[0-9]{2}.*')):
        J.call(writer, 'write', J.add(J.add(',\n', '  "dateModified": '), String2.toJson65536(ts)))
    na = J.call(gatts, 'getString', 'naming_authority')
    id = J.call(gatts, 'getString', 'id')
    if ((String2.isSomething(na) and String2.isSomething(id)) and (J.call(id, 'indexOf', 'doi.org') < 0)):
        J.call(writer, 'write', J.add(J.add(',\n', '  "identifier": '), String2.toJson65536(J.add(J.add(na, '/'), id))))
    else:
        J.call(writer, 'write', J.add(J.add(',\n', '  "identifier": '), String2.toJson65536(J.call(edd, 'datasetID'))))
    ts = J.call(gatts, 'getString', 'product_version')
    if String2.isSomething(ts):
        J.call(writer, 'write', J.add(J.add(',\n', '  "version": '), String2.toJson65536(ts)))
    J.call(writer, 'write', temporalCoverage)
    ilat = None
    ilon = None
    if J.instanceof(eddGrid := edd, 'EDDGrid'):
        ilat = J.call(eddGrid, 'latIndex')
        ilon = J.call(eddGrid, 'lonIndex')
    else:
        ilat = J.call((edd), 'latIndex')
        ilon = J.call((edd), 'lonIndex')
    if ((ilat >= 0) and (ilon >= 0)):
        west = J.call(J.call(edv, 'get', ilon), 'destinationMinDouble')
        east = J.call(J.call(edv, 'get', ilon), 'destinationMaxDouble')
        south = J.call(J.call(edv, 'get', ilat), 'destinationMinDouble')
        north = J.call(J.call(edv, 'get', ilat), 'destinationMaxDouble')
        if ((((not Double.isNaN(west)) and (not Double.isNaN(east))) and (not Double.isNaN(north))) and (not Double.isNaN(south))):
            if (west >= 180):
                west -= 360
                east -= 360
            if ((west < 180) and (east > 180)):
                west = (-180)
                east = 180
            J.call(writer, 'write', J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(J.add(',\n', '  "spatialCoverage": {\n'), '    "@type": "Place",\n'), '    "geo": {\n'), '      "@type": "GeoShape",\n'), '      "box": "'), String2.toJson(south)), ' '), String2.toJson(west)), ' '), String2.toJson(north)), ' '), String2.toJson(east)), '"\n'), '    }\n'), '  }'))
    J.call(writer, 'write', '\n}\n')
