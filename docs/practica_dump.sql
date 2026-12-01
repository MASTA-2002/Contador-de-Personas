/*M!999999\- enable the sandbox mode */ 
-- MariaDB dump 10.19  Distrib 10.6.23-MariaDB, for debian-linux-gnu (x86_64)
--
-- Host: localhost    Database: practica
-- ------------------------------------------------------
-- Server version	10.6.23-MariaDB-0ubuntu0.22.04.1

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Current Database: `practica`
--

CREATE DATABASE /*!32312 IF NOT EXISTS*/ `practica` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci */;

USE `practica`;

--
-- Table structure for table `entidad`
--

DROP TABLE IF EXISTS `entidad`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `entidad` (
  `ID_Entidad` int(11) NOT NULL,
  `Nombre` varchar(100) NOT NULL,
  `Descripcion` varchar(255) DEFAULT NULL,
  `Contacto` varchar(100) DEFAULT NULL,
  `ID_Tipo_Entidad` int(11) DEFAULT NULL,
  PRIMARY KEY (`ID_Entidad`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `entidad`
--

LOCK TABLES `entidad` WRITE;
/*!40000 ALTER TABLE `entidad` DISABLE KEYS */;
INSERT INTO `entidad` VALUES (1,'Camara Contador','Punto de conteo por vision por computadora','',1);
/*!40000 ALTER TABLE `entidad` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `eventos`
--

DROP TABLE IF EXISTS `eventos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `eventos` (
  `ID_Evento` int(11) NOT NULL AUTO_INCREMENT,
  `ID_Registro` int(11) DEFAULT NULL,
  `Fecha` date DEFAULT NULL,
  `Hora` time DEFAULT NULL,
  `Evento` varchar(10) DEFAULT NULL,
  `Genero` varchar(20) DEFAULT NULL,
  `Persona_ID` int(11) DEFAULT NULL,
  PRIMARY KEY (`ID_Evento`),
  KEY `fk_e_registro` (`ID_Registro`),
  CONSTRAINT `fk_e_registro` FOREIGN KEY (`ID_Registro`) REFERENCES `registro_conteo` (`ID_Registro`)
) ENGINE=InnoDB AUTO_INCREMENT=76 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `eventos`
--

LOCK TABLES `eventos` WRITE;
/*!40000 ALTER TABLE `eventos` DISABLE KEYS */;
INSERT INTO `eventos` VALUES (39,1,'2026-07-09','11:34:47','Entrada','Mujer',2),(40,1,'2026-07-09','11:34:47','Entrada','Mujer',4),(41,1,'2026-07-09','11:34:47','Entrada','Hombre',3),(42,2,'2026-07-09','11:34:47','Salida','Hombre',3),(43,2,'2026-07-09','11:34:47','Salida','Mujer',2),(44,3,'2026-07-09','11:34:47','Salida','Mujer',2),(45,3,'2026-07-09','11:34:47','Salida','Mujer',5),(46,3,'2026-07-09','11:34:47','Entrada','Mujer',3),(47,3,'2026-07-09','11:34:47','Entrada','Hombre',4),(48,4,'2026-07-09','11:34:47','Entrada','Mujer',4),(49,4,'2026-07-09','11:34:47','Entrada','Hombre',5),(50,4,'2026-07-09','11:34:47','Entrada','Mujer',2),(51,4,'2026-07-09','11:34:47','Entrada','Hombre',7),(52,4,'2026-07-09','11:34:47','Entrada','Mujer',6),(53,5,'2026-07-09','11:34:47','Salida','Mujer',3),(54,5,'2026-07-09','11:34:47','Entrada','Hombre',2),(55,7,'2026-07-09','11:34:47','Entrada','Hombre',2),(56,7,'2026-07-09','11:34:47','Entrada','Mujer',5),(57,7,'2026-07-09','11:34:47','Entrada','Mujer',6),(58,8,'2026-07-09','11:34:47','Entrada','Mujer',3),(59,8,'2026-07-09','11:34:47','Entrada','Hombre',2),(60,9,'2026-07-09','11:34:47','Salida','Hombre',3),(61,9,'2026-07-09','11:34:47','Salida','Mujer',8),(62,9,'2026-07-09','11:34:47','Salida','Mujer',2),(63,9,'2026-07-09','11:34:47','Entrada','Mujer',4),(64,9,'2026-07-09','11:34:47','Entrada','Hombre',9),(65,9,'2026-07-09','11:34:47','Entrada','Hombre',5),(66,9,'2026-07-09','11:34:47','Entrada','Mujer',6),(67,10,'2026-07-09','11:34:47','Entrada','Hombre',3),(68,10,'2026-07-09','11:34:47','Entrada','Mujer',4),(69,10,'2026-07-09','11:34:47','Entrada','Hombre',7),(70,10,'2026-07-09','11:34:47','Entrada','Mujer',8),(71,10,'2026-07-09','11:34:47','Entrada','Hombre',2),(72,10,'2026-07-09','11:34:47','Entrada','Hombre',10),(73,10,'2026-07-09','11:34:47','Entrada','Hombre',5),(74,10,'2026-07-09','11:34:47','Entrada','Mujer',9),(75,12,'2026-07-09','11:34:47','Salida','Mujer',4);
/*!40000 ALTER TABLE `eventos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `personas`
--

DROP TABLE IF EXISTS `personas`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `personas` (
  `ID_Persona` int(11) NOT NULL,
  `ID_Registro` int(11) DEFAULT NULL,
  `Genero_Aproximado` varchar(20) DEFAULT NULL,
  `Edad_Aproximada` int(11) DEFAULT NULL,
  `Color_Aproximado` varchar(30) DEFAULT NULL,
  `Corte_Cabello` varchar(30) DEFAULT NULL,
  `Altura_Aproximada` float DEFAULT NULL,
  PRIMARY KEY (`ID_Persona`),
  KEY `fk_p_registro` (`ID_Registro`),
  CONSTRAINT `fk_p_registro` FOREIGN KEY (`ID_Registro`) REFERENCES `registro_conteo` (`ID_Registro`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `personas`
--

LOCK TABLES `personas` WRITE;
/*!40000 ALTER TABLE `personas` DISABLE KEYS */;
INSERT INTO `personas` VALUES (2,1,'Hombre',NULL,NULL,NULL,NULL),(3,1,'Hombre',NULL,NULL,NULL,NULL),(4,1,'Mujer',NULL,NULL,NULL,NULL),(5,3,'Hombre',NULL,NULL,NULL,NULL),(6,4,'Mujer',NULL,NULL,NULL,NULL),(7,4,'Hombre',NULL,NULL,NULL,NULL),(8,9,'Mujer',NULL,NULL,NULL,NULL),(9,9,'Mujer',NULL,NULL,NULL,NULL),(10,10,'Hombre',NULL,NULL,NULL,NULL);
/*!40000 ALTER TABLE `personas` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `registro_conteo`
--

DROP TABLE IF EXISTS `registro_conteo`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `registro_conteo` (
  `ID_Registro` int(11) NOT NULL,
  `ID_Entidad` int(11) DEFAULT NULL,
  `Fecha` date DEFAULT NULL,
  `Hora` time DEFAULT NULL,
  `Conteo_Hombres` int(11) DEFAULT 0,
  `Conteo_Mujeres` int(11) DEFAULT 0,
  `Conteo_Total` int(11) GENERATED ALWAYS AS (`Conteo_Hombres` + `Conteo_Mujeres`) STORED,
  PRIMARY KEY (`ID_Registro`),
  KEY `fk_rc_entidad` (`ID_Entidad`),
  CONSTRAINT `fk_rc_entidad` FOREIGN KEY (`ID_Entidad`) REFERENCES `entidad` (`ID_Entidad`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `registro_conteo`
--

LOCK TABLES `registro_conteo` WRITE;
/*!40000 ALTER TABLE `registro_conteo` DISABLE KEYS */;
INSERT INTO `registro_conteo` VALUES (1,1,'2026-07-09','11:34:47',1,2,3),(2,1,'2026-07-09','11:34:47',0,0,0),(3,1,'2026-07-09','11:34:47',1,1,2),(4,1,'2026-07-09','11:34:47',2,3,5),(5,1,'2026-07-09','11:34:47',1,0,1),(6,1,'2026-07-09','11:34:47',0,0,0),(7,1,'2026-07-09','11:34:47',1,2,3),(8,1,'2026-07-09','11:34:47',1,1,2),(9,1,'2026-07-09','11:34:47',2,2,4),(10,1,'2026-07-09','11:34:47',5,3,8),(11,1,'2026-07-09','11:34:47',0,0,0),(12,1,'2026-07-09','11:34:47',0,0,0);
/*!40000 ALTER TABLE `registro_conteo` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-07-09 11:34:47
